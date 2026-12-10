"""Immutable per-check task ranges with exact legacy-domain hashes and bounded RAM."""
import argparse
from collections import Counter
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import sqlite3
from urllib.parse import quote

from json_stream import object_events

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FIELDS = ('schema', 'sources', 'minimum_length', 'maximum_length', 'check_spaces', 'tasks',
          'supported_logical_dimension', 'unsupported_tasks', 'logical_dimension_bound',
          'check_space_counts_by_length')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def packed(value):
    return json.dumps(value, separators=(',', ':'))


def task_for(check, start, k, supported):
    return dict(index=start+k-1, check_space_id=check['id'], n=check['n'], r=check['r'], k=k,
                check_rows=check['check_rows'], supported=k <= supported)


def check_records(connection):
    for ordinal, start, stop, body in connection.execute(
            'SELECT ordinal,task_start,task_stop,body FROM checks ORDER BY ordinal'):
        yield ordinal, start, stop, json.loads(body)


def task_records(connection, supported, first=0, stop=None):
    statement = 'SELECT task_start,task_stop,body FROM checks WHERE task_stop>?'
    parameters = [first]
    if stop is not None:
        statement += ' AND task_start<?'; parameters.append(stop)
    statement += ' ORDER BY ordinal'
    for start, end, body in connection.execute(statement, parameters):
        check = json.loads(body)
        for index in range(max(first, start), min(stop, end) if stop is not None else end):
            yield task_for(check, start, index-start+1, supported)


def unsupported_records(connection, supported):
    for ordinal, start, stop, check in check_records(connection):
        yield from range(min(stop, start+supported), stop)


def array_json(key, values):
    iterator = iter(values); sentinel = object(); first = next(iterator, sentinel)
    yield '  '+json.dumps(key)+': '
    if first is sentinel:
        yield '[]'; return
    yield '[\n'; separator = ''
    for value in itertools.chain([first], iterator):
        yield separator
        yield '\n'.join('    '+line for line in json.dumps(value, indent=2).splitlines())
        separator = ',\n'
    yield '\n  ]'


def legacy_json(connection, metadata):
    """Emit exactly json.dumps(tasks_exact.py's result, indent=2)+'\\n'."""
    yield '{\n'
    for position, name in enumerate(FIELDS):
        if position:
            yield ',\n'
        if name == 'check_spaces':
            yield from array_json(name, (record[3] for record in check_records(connection)))
        elif name == 'tasks':
            yield from array_json(name, task_records(connection, metadata['supported_logical_dimension']))
        elif name == 'unsupported_tasks':
            yield from array_json(name, unsupported_records(connection, metadata['supported_logical_dimension']))
        else:
            lines = json.dumps(metadata[name], indent=2).splitlines()
            yield '  '+json.dumps(name)+': '+lines[0]
            for line in lines[1:]:
                yield '\n  '+line
    yield '\n}\n'


def stream_legacy(connection, metadata, destination=None):
    digest = hashlib.sha256(); count = 0
    stream = destination.open('wb') if destination else None
    try:
        for piece in legacy_json(connection, metadata):
            data = piece.encode('utf-8'); digest.update(data); count += len(data)
            if stream:
                stream.write(data)
    finally:
        if stream:
            stream.close()
    return digest.hexdigest(), count


def create(source, output, minimum, maximum, supported, source_name=None,
           expected_manifest=None, metadata_expected=None, export_legacy=False):
    if output.exists() or min(minimum, maximum, supported) < 1 or minimum > maximum:
        raise ValueError('Use a fresh output and a valid length/dimension interval')
    source_hash = sha(source)
    temporary = output.with_name(output.name+f'.building-{os.getpid()}')
    temporary.mkdir(parents=True)
    db = temporary/'domain.sqlite'; connection = sqlite3.connect(db)
    connection.executescript('''
        PRAGMA synchronous=FULL;
        PRAGMA journal_mode=DELETE;
        PRAGMA cache_size=-8192;
        PRAGMA temp_store=FILE;
        CREATE TABLE metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE checks (
            ordinal INTEGER PRIMARY KEY, check_id TEXT UNIQUE NOT NULL,
            n INTEGER NOT NULL, r INTEGER NOT NULL, length_ordinal INTEGER NOT NULL,
            task_start INTEGER NOT NULL, task_stop INTEGER NOT NULL, body TEXT NOT NULL,
            CHECK(task_stop >= task_start));
        CREATE INDEX checks_task_start ON checks(task_start);
        CREATE UNIQUE INDEX checks_length_ordinal ON checks(n,length_ordinal);
    ''')
    source_metadata = {}; source_arrays = {}; counts = Counter(); count = tasks = unsupported_count = 0
    try:
        for kind, key, value in object_events(source):
            if kind == 'value':
                source_metadata[key] = value
            elif kind == 'end':
                source_arrays[key] = value
            elif key == 'check_spaces' and minimum <= value['n'] <= maximum:
                check = value; n, r = check['n'], check['r']
                assert isinstance(n, int) and isinstance(r, int) and len(check['check_rows']) == r
                assert 0 < r <= n//2 and all(isinstance(v, int) and 0 < v < 1 << n for v in check['check_rows'])
                points = [sum(((row >> j)&1) << i for i, row in enumerate(check['check_rows'])) for j in range(n)]
                assert 0 not in points and len(set(points)) != n
                dimension_count = n//2-r
                connection.execute('INSERT INTO checks VALUES (?,?,?,?,?,?,?,?)',
                    (count, check['id'], n, r, counts[n], tasks, tasks+dimension_count, packed(check)))
                count += 1; counts[n] += 1; tasks += dimension_count
                unsupported_count += max(0, dimension_count-supported)
                if count % 1024 == 0:
                    connection.commit()
        assert source_metadata['schema'] == 'd2-complete-check-domain-v1'
        assert source_metadata['minimum_length'] <= minimum <= maximum <= source_metadata['maximum_length']
        assert 'check_spaces' in source_arrays and sha(source) == source_hash
        metadata = dict(schema='d2-logical-task-domain-v1', sources={source_name or str(source): source_hash},
                        minimum_length=minimum, maximum_length=maximum, supported_logical_dimension=supported,
                        logical_dimension_bound='N=k+r<=floor(n/2)',
                        check_space_counts_by_length={str(n): counts[n] for n in range(minimum, maximum+1)})
        if metadata_expected is not None:
            assert metadata == metadata_expected, 'Original manifest metadata differs from exact regeneration'
        connection.commit()
        scientific_hash, legacy_bytes = stream_legacy(connection, metadata,
            temporary/'manifest.json' if export_legacy else None)
        if expected_manifest:
            assert scientific_hash == sha(expected_manifest), 'Regenerated legacy bytes differ from authoritative manifest'
        metadata.update(task_count=tasks, check_count=count, unsupported_task_count=unsupported_count,
                        scientific_domain_sha256=scientific_hash, legacy_manifest_bytes=legacy_bytes)
        connection.executemany('INSERT INTO metadata VALUES (?,?)', [(key, packed(value)) for key, value in metadata.items()])
        connection.commit(); connection.close()
        manifest = dict(schema='d2-indexed-logical-task-domain-v1', database_file='domain.sqlite',
                        database_sha256=sha(db), scientific_domain_sha256=scientific_hash,
                        source=dict(path=str(source), sha256=source_hash),
                        original_manifest=dict(path=str(expected_manifest), sha256=scientific_hash) if expected_manifest else None,
                        minimum_length=minimum, maximum_length=maximum, supported_logical_dimension=supported,
                        check_count=count, task_count=tasks, unsupported_task_count=unsupported_count,
                        legacy_manifest_bytes=legacy_bytes,
                        global_index_rule='Check order from complete source; k=1..floor(n/2)-r; index=task_start+k-1',
                        builder_sources={str(path): sha(path) for path in (Path(__file__), HERE/'json_stream.py')})
        (temporary/'index.json').write_text(json.dumps(manifest, indent=2)+'\n')
        output.parent.mkdir(parents=True, exist_ok=True); temporary.replace(output)
        return manifest
    except BaseException:
        connection.close()
        # Keep incomplete evidence visibly separate; it can never open as an index.
        raise


def from_manifest(path, output, source_root=REPO, export_legacy=False):
    metadata = {}; arrays = {}
    for kind, name, value in object_events(path):
        if kind == 'value':
            metadata[name] = value
        elif kind == 'end':
            arrays[name] = value
    assert metadata['schema'] == 'd2-logical-task-domain-v1'
    assert set(metadata)|set(arrays) == set(FIELDS) and len(metadata['sources']) == 1
    source_name, source_hash = next(iter(metadata['sources'].items()))
    source = source_root/source_name
    assert sha(source) == source_hash
    result = create(source, output, metadata['minimum_length'], metadata['maximum_length'],
                    metadata['supported_logical_dimension'], source_name=source_name,
                    expected_manifest=path, metadata_expected=metadata, export_legacy=export_legacy)
    assert result['task_count'] == arrays['tasks'] and result['check_count'] == arrays['check_spaces']
    assert result['unsupported_task_count'] == arrays['unsupported_tasks']
    return result


class Domain:
    def __init__(self, directory, expected_domain_sha256=None, expected_index_manifest_sha256=None):
        self.directory = Path(directory).resolve(); self.manifest_path = self.directory/'index.json'
        self.index_sha256 = sha(self.manifest_path)
        if expected_index_manifest_sha256 is not None and self.index_sha256 != expected_index_manifest_sha256:
            raise ValueError('Index manifest differs from pinned publication hash')
        self.manifest = json.loads(self.manifest_path.read_text())
        if self.manifest['schema'] != 'd2-indexed-logical-task-domain-v1' or self.manifest['database_file'] != 'domain.sqlite':
            raise ValueError('Unexpected indexed-domain schema')
        db = self.directory/'domain.sqlite'
        if sha(db) != self.manifest['database_sha256']:
            raise ValueError('Indexed domain database changed')
        uri = 'file:'+quote(str(db), safe='/')+'?mode=ro&immutable=1'
        self.connection = sqlite3.connect(uri, uri=True)
        self.connection.execute('PRAGMA query_only=ON'); self.connection.execute('PRAGMA cache_size=-8192')
        self.metadata = {name: json.loads(value) for name, value in self.connection.execute('SELECT name,value FROM metadata')}
        for key in ('scientific_domain_sha256', 'task_count', 'check_count', 'minimum_length', 'maximum_length',
                    'supported_logical_dimension', 'unsupported_task_count', 'legacy_manifest_bytes'):
            if self.metadata[key] != self.manifest[key]:
                raise ValueError('Index metadata differs from its manifest: '+key)
        self.domain_sha256 = self.metadata['scientific_domain_sha256']
        if expected_domain_sha256 is not None and expected_domain_sha256 != self.domain_sha256:
            raise ValueError('Index belongs to another scientific task domain')

    def verify(self):
        position = checks = unsupported = 0
        counts = Counter()
        for ordinal, check_id, n, r, length_ordinal, start, stop, body in self.connection.execute('SELECT ordinal,check_id,n,r,length_ordinal,task_start,task_stop,body FROM checks ORDER BY ordinal'):
            check = json.loads(body)
            assert (check_id,n,r)==(check['id'],check['n'],check['r']) and length_ordinal==counts[str(n)]
            assert ordinal == checks and start == position and stop-start == check['n']//2-check['r']
            assert self.metadata['minimum_length'] <= check['n'] <= self.metadata['maximum_length']
            counts[str(check['n'])] += 1
            checks += 1; position = stop
            unsupported += max(0, stop-start-self.metadata['supported_logical_dimension'])
        assert position == self.metadata['task_count'] and checks == self.metadata['check_count']
        assert unsupported == self.metadata['unsupported_task_count']
        assert {str(n): counts[str(n)] for n in range(self.metadata['minimum_length'], self.metadata['maximum_length']+1)} == self.metadata['check_space_counts_by_length']
        digest, size = stream_legacy(self.connection, self.metadata)
        assert digest == self.domain_sha256 and size == self.metadata['legacy_manifest_bytes']
        return dict(passed=True, index_manifest_sha256=self.index_sha256, scientific_domain_sha256=digest, task_count=position, check_count=checks)

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def lookup(self, index):
        if not isinstance(index, int) or not 0 <= index < self.metadata['task_count']:
            raise IndexError('Global task index outside complete domain')
        row = self.connection.execute('SELECT task_start,body FROM checks WHERE task_start<=? AND task_stop>? '
                                      'ORDER BY task_start DESC,ordinal DESC LIMIT 1', (index, index)).fetchone()
        if row is None:
            raise ValueError('Gap in indexed task ranges')
        start, body = row
        return task_for(json.loads(body), start, index-start+1, self.metadata['supported_logical_dimension'])

    def checks(self, length=None, first=0, stop=None):
        if length is None:
            statement = 'SELECT ordinal,task_start,task_stop,body FROM checks WHERE ordinal>=?'; args = [first]
            if stop is not None:
                statement += ' AND ordinal<?'; args.append(stop)
            statement += ' ORDER BY ordinal'
        else:
            statement = 'SELECT ordinal,task_start,task_stop,body FROM checks WHERE n=? AND length_ordinal>=?'; args = [length, first]
            if stop is not None:
                statement += ' AND length_ordinal<?'; args.append(stop)
            statement += ' ORDER BY length_ordinal'
        for ordinal, start, end, body in self.connection.execute(statement, args):
            yield ordinal, start, end, json.loads(body)

    def tasks(self, first=0, stop=None):
        if stop is None:
            stop = self.metadata['task_count']
        if not 0 <= first <= stop <= self.metadata['task_count']:
            raise ValueError('Task interval outside complete domain')
        yield from task_records(self.connection, self.metadata['supported_logical_dimension'], first, stop)

    def packet(self, index):
        task = self.lookup(index)
        return dict(schema='d2-bound-task-packet-v1', task=task, domain_sha256=self.domain_sha256,
                    index_manifest_sha256=self.index_sha256, database_sha256=self.manifest['database_sha256'],
                    source=self.manifest['source'], complete_domain_task_count=self.metadata['task_count'])


def main():
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest='mode', required=True)
    b = sub.add_parser('build'); b.add_argument('source', type=Path); b.add_argument('output', type=Path)
    b.add_argument('--minimum-length', type=int, required=True); b.add_argument('--maximum-length', type=int, required=True)
    b.add_argument('--supported-logical-dimension', type=int, required=True); b.add_argument('--export-legacy', action='store_true')
    i = sub.add_parser('import'); i.add_argument('manifest', type=Path); i.add_argument('output', type=Path)
    i.add_argument('--source-root', type=Path, default=REPO); i.add_argument('--export-legacy', action='store_true')
    q = sub.add_parser('lookup'); q.add_argument('index', type=Path); q.add_argument('task', type=int)
    q.add_argument('--expected-domain-sha256'); q.add_argument('--expected-index-manifest-sha256')
    v = sub.add_parser('verify'); v.add_argument('index', type=Path)
    e = sub.add_parser('export'); e.add_argument('index', type=Path); e.add_argument('output', type=Path)
    a = p.parse_args()
    if a.mode == 'build':
        result = create(a.source, a.output, a.minimum_length, a.maximum_length,
                        a.supported_logical_dimension, export_legacy=a.export_legacy)
    elif a.mode == 'import':
        result = from_manifest(a.manifest, a.output, a.source_root, a.export_legacy)
    elif a.mode == 'lookup':
        with Domain(a.index, a.expected_domain_sha256, a.expected_index_manifest_sha256) as domain:
            result = domain.packet(a.task)
    elif a.mode == 'verify':
        with Domain(a.index) as domain:
            result = domain.verify()
    else:
        if a.output.exists():
            raise ValueError('Refusing to overwrite an exported manifest')
        with Domain(a.index) as domain:
            digest, size = stream_legacy(domain.connection, domain.metadata, a.output)
            assert digest == domain.domain_sha256
            result = dict(manifest_sha256=digest, bytes=size, output=str(a.output))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
