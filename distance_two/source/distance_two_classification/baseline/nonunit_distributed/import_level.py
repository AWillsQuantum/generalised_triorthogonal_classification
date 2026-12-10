"""Audit a complete n28/r3 parent chain and import its materialized raw level."""
import argparse
import fcntl
import hashlib
import heapq
from itertools import combinations_with_replacement
import json
import math
import os
from pathlib import Path
import resource
import shutil
from geometry import properties,validate_header

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def verify_execution(receipt):
    assert receipt['process_control_sha256']==sha(HERE.parent/'staged_production/process_control.py')
    assert receipt['driver_sha256']==sha(HERE/'driver.py')
    assert receipt['resource_runner_sha256']==sha(HERE/'resource_runner.py')
    assert isinstance(receipt['memory_limit_mib'],int) and 64<=receipt['memory_limit_mib']<=65536
    assert receipt['memory_limit_kind'] in ('address_space_linux','none_local_control')


def rank(rows):
    pivots = {}
    for value in rows:
        while value:
            bit = value.bit_length()-1
            if bit not in pivots:
                pivots[bit] = value
                break
            value ^= pivots[bit]
    return len(pivots)



def immutable_json(path, value):
    data = (json.dumps(value, indent=2)+'\n').encode()
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Refusing unequal existing evidence: '+str(path))
        return
    temporary = path.with_name(path.name+f'.tmp-{os.getpid()}')
    temporary.write_bytes(data)
    temporary.replace(path)


def ensure_file_limit(streams):
    """A streaming exact merge needs one descriptor per shard plus a reserve."""
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    needed = streams+64
    if soft != resource.RLIM_INFINITY and soft < needed:
        if hard != resource.RLIM_INFINITY and hard < needed:
            raise ValueError(f'Exact merge needs at least {needed} open files; hard limit is {hard}. '
                             'Use fewer parent ranges or raise the job file-descriptor limit.')
        resource.setrlimit(resource.RLIMIT_NOFILE, (needed, hard))


class ChainAudit:
    def __init__(self, worker_hash, ledgers, indexes, path_maps=()):
        self.worker_hash = worker_hash
        self.paths = {sha(path): path.resolve() for path in ledgers}
        self.indexes = {sha(path): path.resolve() for path in indexes}
        self.path_maps = path_maps
        self.objects = {}; self.complete = {}; self.active = set(); self.checked_indexes = set()

    def record(self, path, expected=None):
        path = Path(path).resolve(); digest = sha(path)
        if expected is not None:
            assert digest == expected, str(path)
        old = self.objects.setdefault(str(path), digest)
        assert old == digest
        return digest

    def resolve(self, name):
        for old, new in self.path_maps:
            for candidate in (Path(name), Path(name).resolve()):
                try:
                    suffix = candidate.relative_to(old)
                except ValueError:
                    continue
                return (new/suffix).resolve()
        return Path(name).resolve()

    def ledger_rows(self, path):
        with path.open() as stream:
            header = json.loads(next(stream))
            assert header['kind'] == 'ledger' and header['schema'] == 'd2-full-orbit-ledger-v1'
            n, q = header['n'], header['q']
            validate_header(header)
            yield header
            previous = None; count = weighted = 0
            for line in stream:
                row = json.loads(line); key = tuple(row['key'])
                assert row['kind'] == 'orbit' and row['id'] == count
                assert previous is None or previous < key
                assert all(isinstance(v, int) and 0 <= v < 1 << 64 for v in key)
                assert len(row['rows']) == q and rank(row['rows']) == q
                assert all(isinstance(v, int) and 0 <= v < 1 << header['quotient_dimension'] for v in row['rows'])
                assert row['automorphism_order'] > 0 and row['orbit_size'] > 0
                assert row['automorphism_order']*row['orbit_size'] == header['support_order']
                count += 1; weighted += row['orbit_size']; previous = key
                yield row
            assert count == header['orbit_count']

    def index(self, digest, parent, header, parent_receipt_hash):
        if digest in self.checked_indexes:
            return read(self.indexes[digest])
        assert digest in self.indexes, 'Supply the hash-bound --parent-index for every indexed shard'
        path = self.indexes[digest]; self.record(path, digest); index = read(path)
        assert index['schema'] == 'd2-full-parent-segment-index-v1'
        assert index['parent_sha256'] == sha(parent) and index['parent_receipt_sha256'] == parent_receipt_hash
        assert index['parent_header'] == header and index['parent_worker_sha256'] == self.worker_hash
        assert index['indexer_sha256'] == sha(HERE/'indexed.py') and index['driver_sha256'] == sha(HERE/'driver.py')
        assert index['geometry_sha256']==sha(HERE/'geometry.py')
        self.record(path.parent/'parent.receipt.original.json', parent_receipt_hash)
        assert read(path.parent/'parent.receipt.original.json') == read(parent.with_suffix('.receipt.json'))
        rows = self.ledger_rows(parent); assert next(rows) == header
        boundary = weighted = 0
        for segment in index['segments']:
            assert segment['start'] == boundary < segment['stop'] <= header['orbit_count']
            assert Path(segment['file']).name == segment['file']
            piece = path.parent/segment['file']; self.record(piece, segment['sha256'])
            with piece.open() as stream:
                for line in stream:
                    row = json.loads(line)
                    assert row == next(rows) and row['id'] == boundary
                    boundary += 1; weighted += row['orbit_size']
            assert boundary == segment['stop']
        assert next(rows, None) is None and boundary == header['orbit_count']
        assert weighted == index['weighted_subspaces']
        self.checked_indexes.add(digest)
        return index

    def audit(self, path):
        path = path.resolve(); digest = self.record(path)
        if digest in self.complete:
            return self.complete[digest]
        assert digest not in self.active, 'Cyclic parent chain'
        self.active.add(digest)
        receipt_path = path.with_suffix('.receipt.json'); receipt_hash = self.record(receipt_path)
        receipt = read(receipt_path); rows = self.ledger_rows(path); header = next(rows)
        assert receipt['schema'] == 'd2-full-orbit-ledger-receipt-v1'
        assert receipt['stdout_sha256'] == digest and receipt['header'] == header
        assert receipt['worker_sha256'] == self.worker_hash
        if 'shards' not in receipt:
            verify_execution(receipt)
            assert receipt['command'] == list(map(str, ['export', header['n'], header['q'], *header['checks']]))
            assert receipt['scope'] == 'ALL isotropic orbits, including nonprojective and zero-output parents'
            assert header['q']==0 and header['orbit_count']==1, 'Only the unique q0 root may seed a complete nonunit chain'
            root=next(rows);assert root['id']==0 and root['rows']==[] and root['orbit_size']==1
            assert root['automorphism_order']==header['support_order'] and next(rows,None) is None
            weighted=1
            seed = True; parent_hash = None
        else:
            parent_hash = receipt['parent_sha256']
            assert parent_hash in self.paths, 'Supply every ancestor with --parent-ledger'
            parent = self.paths[parent_hash]; parent_result = self.audit(parent)
            parent_header = parent_result['header']; parent_receipt_hash = sha(parent.with_suffix('.receipt.json'))
            assert receipt['parent_receipt_sha256'] == parent_receipt_hash
            assert header['q'] == parent_header['q']+1
            assert all(header[k] == parent_header[k] for k in ('n', 'r', 'checks', 'support_order', 'quotient_dimension'))
            assert receipt['earliest_origin_rule'] == 'minimum(global parent ID, extension orbit ordinal)'
            infos = []
            for item in receipt['shards']:
                shard_path = self.resolve(item['path']); self.record(shard_path, item['stdout_sha256'])
                self.record(shard_path.with_suffix('.receipt.json'), item['receipt_sha256'])
                info = read(shard_path.with_suffix('.receipt.json'))
                verify_execution(info)
                assert info['schema'] == 'd2-orbit-parent-shard-receipt-v1'
                assert info['stdout_sha256'] == item['stdout_sha256'] and info['worker_sha256'] == self.worker_hash
                assert info['parent_sha256'] == parent_hash and info['parent_receipt_sha256'] == parent_receipt_hash
                assert info['parent_count'] == parent_header['orbit_count']
                assert info['command'] == list(map(str, ['shard', header['n'], header['q'],
                    parent_header['orbit_count'], info['start'], info['stop'], info['filter'], *header['checks']]))
                assert all(info[k] == info['statistics'][k] for k in ('start', 'stop', 'filter', 'parent_count'))
                assert info['filter'] == receipt['filter']
                assert info['header']['kind'] == 'shard' and info['header']['schema'] == header['schema']
                assert all(info['header'][k] == header[k] for k in ('n', 'q', 'r', 'checks', 'support_order', 'quotient_dimension'))
                if 'index_sha256' in info:
                    index = self.index(info['index_sha256'], parent, parent_header, parent_receipt_hash)
                    assert isinstance(info['segment_id'], int) and 0 <= info['segment_id'] < len(index['segments'])
                    segment = index['segments'][info['segment_id']]
                    assert info['segment_sha256'] == segment['sha256']
                    assert info['start'] == segment['start'] and info['stop'] == segment['stop']
                    assert info['indexed_driver_sha256'] == sha(HERE/'indexed.py')
                infos.append((info, shard_path))
            infos.sort(key=lambda pair: pair[0]['start']); boundary = 0
            for info, shard_path in infos:
                assert info['start'] == boundary < info['stop'] <= parent_header['orbit_count']
                boundary = info['stop']
            assert boundary == parent_header['orbit_count']
            ensure_file_limit(len(infos))
            streams = []; heap = []; counts = [0]*len(infos); previous = [None]*len(infos)
            def advance(i):
                line = streams[i].readline(); assert line, 'Truncated shard'
                row = json.loads(line); info = infos[i][0]
                if row['kind'] == 'statistics':
                    assert row == info['statistics'] and counts[i] == info['header']['orbit_count']
                    assert not streams[i].readline()
                    return
                assert row['kind'] == 'orbit' and row['id'] == counts[i]
                assert info['start'] <= row['parent_id'] < info['stop'] and row['extension_id'] >= 0
                key = tuple(row['key']); assert previous[i] is None or previous[i] < key
                assert row['orbit_size'] > 0 and row['orbit_size']*row['automorphism_order'] == header['support_order']
                previous[i] = key; counts[i] += 1; heapq.heappush(heap, (key, i, row))
            count = duplicates = weighted = 0
            try:
                for i, (info, shard_path) in enumerate(infos):
                    streams.append(shard_path.open()); assert json.loads(next(streams[i])) == info['header']; advance(i)
                while heap:
                    key = heap[0][0]; equal = []
                    while heap and heap[0][0] == key:
                        _, i, row = heapq.heappop(heap); equal.append(row); advance(i)
                    best = min(equal, key=lambda row: (row['parent_id'], row['extension_id']))
                    assert len({row['automorphism_order'] for row in equal}) == 1
                    assert len({row['orbit_size'] for row in equal}) == 1
                    expected = dict(best, id=count)
                    assert next(rows) == expected, 'Merged ledger differs from exact earliest-origin deduplication'
                    count += 1; weighted += best['orbit_size']; duplicates += len(equal)-1
                assert next(rows, None) is None and count == header['orbit_count']
            finally:
                for stream in streams:
                    stream.close()
            assert duplicates == receipt['global_duplicate_children']
            assert weighted == receipt['weighted_subspaces']
            seed = False
        answer = dict(path=str(path), sha256=digest, receipt_sha256=receipt_hash, header=header,
                      weighted_subspaces=weighted, complete_native_seed=seed,
                      parent_sha256=parent_hash)
        self.complete[digest] = answer; self.active.remove(digest)
        return answer


def validate_raw(path, task, header, complete_weight):
    count = weighted = 0; census = None
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            assert census is None, 'Records after final census'
            assert all(row[k] == task[k] for k in ('n', 'r', 'k'))
            if row['kind'] == 'census':
                census = row
                continue
            assert row['kind'] == 'raw_candidate' and row['check_rows'] == task['check_rows']
            logical = row['logical_rows']; n, q = task['n'], task['k']; unit = (1 << n)-1
            assert len(logical) == q and all(isinstance(v, int) and 0 < v <= unit for v in logical)
            physical = logical+task['check_rows']
            assert rank(physical) == q+task['r']
            assert all((h & a & b).bit_count() % 2 == 0 for h in task['check_rows'] for a,b in combinations_with_replacement(physical,2))
            assert len({tuple((value >> j)&1 for value in physical) for j in range(n)}) == n
            pairs = list(combinations_with_replacement(logical, 2))
            contractions = [sum(((value & a & b).bit_count() % 2) << i for i, (a, b) in enumerate(pairs)) for value in logical]
            assert rank(contractions) == row['intrinsic_k'] > 0
            assert row['d_Z'] == 2 and row['error_coefficient'] == properties(n,tuple(task['check_rows']))['error_coefficient'] > 0
            assert isinstance(row['orbit_size'], int) and row['orbit_size'] > 0
            count += 1; weighted += row['orbit_size']
    assert census is not None and census['mode'] == 'orbits'
    assert census['quotient_dimension'] == header['quotient_dimension']
    assert census['representatives'] == header['orbit_count']
    assert census['weighted_subspaces'] == complete_weight
    assert census['nonzero_representatives'] == count and census['weighted_nonzero'] == weighted
    assert 0 <= weighted <= census['weighted_projective'] <= census['weighted_subspaces']
    assert 0 <= count <= census['projective_representatives'] <= census['representatives']
    return census


def import_level(domain_path, campaign, task_index, ledger_path, raw_path, worker, build,
                 parent_ledgers=(), parent_indexes=(), path_maps=(), source_root=ROOT):
    if not __debug__:
        raise RuntimeError('This auditor requires enabled assertions')
    domain = read(domain_path); domain_hash = sha(domain_path); task = domain['tasks'][task_index]
    assert task['index'] == task_index and task['supported']
    check = next(c for c in domain['check_spaces'] if c['id'] == task['check_space_id'])
    assert all(task[k] == check[k] for k in ('n', 'r', 'check_rows'))
    assert task['r']==3 and task['n']==28 and 1<=task['k']<=11
    properties(task['n'],tuple(task['check_rows']))
    worker_hash = sha(worker); build_record = read(build)
    assert build_record['binary_sha256'] == worker_hash
    for name, digest in build_record['inputs']['sources'].items():
        assert sha(source_root/name) == digest, name
    chain = ChainAudit(worker_hash, [ledger_path, *parent_ledgers], parent_indexes, path_maps)
    verified = chain.audit(ledger_path)
    header = verified['header']
    assert header['n'] == task['n'] and header['q'] == task['k'] and header['checks'] == task['check_rows']
    raw_receipt_path = raw_path.with_suffix('.receipt.json'); raw_receipt = read(raw_receipt_path)
    verify_execution(raw_receipt)
    assert raw_receipt['schema'] == 'd2-materialized-raw-level-v1' and raw_receipt['worker_sha256'] == worker_hash
    assert raw_receipt['parent_sha256'] == verified['sha256'] and raw_receipt['parent_receipt_sha256'] == verified['receipt_sha256']
    assert raw_receipt['command'] == list(map(str, ['materialize', task['n'], task['k'], header['orbit_count'], *task['check_rows']]))
    raw_hash = chain.record(raw_path, raw_receipt['stdout_sha256']); chain.record(raw_receipt_path)
    census = validate_raw(raw_path, task, header, verified['weighted_subspaces'])
    identity = dict(schema='d2-staged-raw-level-input-v1', domain_sha256=domain_hash,
                    worker_sha256=worker_hash, **{k: task[k] for k in ('check_space_id', 'n', 'r', 'k', 'check_rows')})
    source_hashes = {str(path): sha(path) for path in (Path(__file__), HERE/'driver.py', HERE/'indexed.py',HERE/'geometry.py',HERE/'resource_runner.py',HERE.parent/'staged_production/process_control.py')}
    report = dict(schema='d2-nonunit-distributed-raw-import-v1', passed=True, inputs=identity, task_index=task_index,
                  census=census, full_parent_chain=list(chain.complete.values()),
                  indexed_parents=sorted(chain.checked_indexes), evidence=chain.objects,
                  raw_stdout_sha256=raw_hash, worker_build_sha256=sha(build),
                  worker_build_path=str(build.resolve()), domain_path=str(domain_path.resolve()),
                  audited_sources=source_hashes, scientific_scope='Complete n28/r3 isotropic orbit level from unique q0 root and exhaustive disjoint full-parent extensions; physical rows preserved',
                  exact_census_formula=None,completeness_method='Complete q0 ancestry, gap-free full-parent ranges, exact marked-code key deduplication; no unit symplectic mass formula.')
    directory = campaign/'raw-cache'/task['check_space_id']; directory.mkdir(parents=True, exist_ok=True)
    target = directory/f'q{task["k"]:02}.jsonl'; receipt_path = target.with_suffix('.receipt.json')
    import_path = directory/f'q{task["k"]:02}.import.json'
    with (directory/f'q{task["k"]:02}.import.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if target.exists():
            assert sha(target) == raw_hash, 'Existing raw bytes belong to another execution'
        else:
            temporary = target.with_name(target.name+f'.tmp-{os.getpid()}')
            try:
                shutil.copyfile(raw_path, temporary); assert sha(temporary) == raw_hash
                temporary.replace(target)
            finally:
                if temporary.exists():
                    temporary.unlink()
        immutable_json(import_path, report)
        final = dict(schema='d2-staged-raw-level-receipt-v1', inputs=identity, stdout_sha256=raw_hash,
                     census=census, completed_execution=import_path.name, adapter_sha256=sha(Path(__file__)),
                     distributed_evidence=dict(import_report=import_path.name, import_report_sha256=sha(import_path),
                         ledger_sha256=verified['sha256'], ledger_receipt_sha256=verified['receipt_sha256'],
                         worker_build_sha256=sha(build), materialization_receipt_sha256=sha(raw_receipt_path)))
        immutable_json(receipt_path, final)
    return dict(passed=True, task_index=task_index, candidates=census['nonzero_representatives'],
                full_orbits=census['representatives'], raw_path=str(target), raw_receipt_sha256=sha(receipt_path),
                import_report_sha256=sha(import_path), audited_levels=len(chain.complete))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path); p.add_argument('campaign', type=Path)
    p.add_argument('--task', type=int, required=True)
    for name in ('ledger', 'raw', 'worker', 'build'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--parent-ledger', type=Path, action='append', default=[])
    p.add_argument('--parent-index', type=Path, action='append', default=[])
    p.add_argument('--path-map', action='append', default=[], help='OLD_PREFIX=LOCAL_PREFIX for relocated shard paths')
    p.add_argument('--source-root', type=Path, default=ROOT)
    a = p.parse_args(); maps = [(Path(old), Path(new)) for old, new in (value.split('=', 1) for value in a.path_map)]
    print(json.dumps(import_level(a.domain, a.campaign, a.task, a.ledger, a.raw, a.worker, a.build,
                                 a.parent_ledger, a.parent_index, maps, a.source_root)))


if __name__ == '__main__':
    main()
