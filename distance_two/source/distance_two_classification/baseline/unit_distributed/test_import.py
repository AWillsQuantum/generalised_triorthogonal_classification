"""Relocation, replay and corruption tests for the distributed raw importer."""
import argparse
import json
from pathlib import Path
import resource
import shutil

import import_level as importer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Fresh test output required')
    a.output.mkdir(parents=True)
    original = HERE/'local-control'; fixture = a.output/'relocated'; fixture.mkdir()
    for name in ('n26-q4-index', 'n26-q5-index', 'q5-shards', 'q6-shards'):
        shutil.copytree(original/name, fixture/name)
    for name in ('n26-q4', 'n26-q5', 'n26-q6', 'n26-q6-raw'):
        for suffix in ('.jsonl', '.receipt.json'):
            shutil.copy2(original/(name+suffix), fixture/(name+suffix))
    domain = ROOT/'distance_two_classification/data/tasks25-26.json'
    worker = HERE/'build/worker'; build = worker.with_suffix('.build.json')
    parents = [fixture/'n26-q4.jsonl', fixture/'n26-q5.jsonl']
    indexes = [fixture/'n26-q4-index/index.json', fixture/'n26-q5-index/index.json']
    def run(destination, supplied_parents=parents, supplied_indexes=indexes):
        return importer.import_level(domain, destination, 297, fixture/'n26-q6.jsonl',
            fixture/'n26-q6-raw.jsonl', worker, build, supplied_parents, supplied_indexes,
            [(original, fixture)])
    valid = a.output/'valid'
    original_limits = resource.getrlimit(resource.RLIMIT_NOFILE)
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, original_limits[1]))
        result = run(valid)
        assert resource.getrlimit(resource.RLIMIT_NOFILE)[0] >= 64
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, original_limits)
    files = list(valid.rglob('*.json'))+list(valid.rglob('*.jsonl'))
    before = {str(path): (path.stat().st_mtime_ns, importer.sha(path)) for path in files}
    assert run(valid) == result
    assert before == {str(path): (path.stat().st_mtime_ns, importer.sha(path)) for path in files}
    cases = [dict(name='relocated-complete-chain', passed=True),
             dict(name='raises-soft-file-limit-within-existing-hard-limit', passed=True),
             dict(name='idempotent-resume-retains-bytes-and-mtimes', passed=True)]
    originals = {}
    def edit(path, fn):
        originals.setdefault(path, path.read_bytes())
        value = json.loads(path.read_text()); fn(value)
        path.write_text(json.dumps(value)+'\n')
    def rewrite_lines(path, fn):
        originals.setdefault(path, path.read_bytes())
        rows = [json.loads(line) for line in path.read_text().splitlines()]; fn(rows)
        path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    def refresh_materialization_hashes():
        edit(fixture/'n26-q6-raw.receipt.json', lambda j: j.update(
            stdout_sha256=importer.sha(fixture/'n26-q6-raw.jsonl'),
            parent_receipt_sha256=importer.sha(fixture/'n26-q6.receipt.json')))
    def rejected(name, fn=None, supplied_parents=parents, supplied_indexes=indexes):
        destination = a.output/name
        try:
            if fn:
                fn()
            try:
                run(destination, supplied_parents, supplied_indexes)
            except (AssertionError, ValueError, KeyError, StopIteration):
                assert not list(destination.rglob('q06.receipt.json'))
                cases.append(dict(name=name, passed=True))
            else:
                raise AssertionError('Invalid input accepted: '+name)
        finally:
            for path, data in originals.items():
                path.write_bytes(data)
            originals.clear()
    rejected('missing-ancestor', supplied_parents=parents[1:])
    rejected('missing-index', supplied_indexes=indexes[1:])
    rejected('parent-receipt-tamper', lambda: edit(fixture/'n26-q4.receipt.json', lambda j: j.update(export_threads=999)))
    segment = fixture/'n26-q4-index/segment-000000.jsonl'
    rejected('changed-parent-segment', lambda: rewrite_lines(segment, lambda rows: rows[0]['rows'].__setitem__(0, 0)))
    def gap():
        edit(fixture/'n26-q6.receipt.json', lambda j: j['shards'].pop(0))
        refresh_materialization_hashes()
    rejected('missing-parent-range-with-rebound-receipt', gap)
    def overlap():
        edit(fixture/'n26-q6.receipt.json', lambda j: j['shards'].append(j['shards'][0]))
        refresh_materialization_hashes()
    rejected('overlapping-parent-ranges-with-rebound-receipt', overlap)
    def negative_segment():
        merge_receipt = fixture/'n26-q6.receipt.json'
        entry = json.loads(merge_receipt.read_text())['shards'][-1]
        last_receipt = (fixture/'q6-shards'/Path(entry['path']).name).with_suffix('.receipt.json')
        edit(last_receipt, lambda j: j.update(segment_id=-1))
        edit(merge_receipt, lambda j: j['shards'][-1].update(receipt_sha256=importer.sha(last_receipt)))
        refresh_materialization_hashes()
    rejected('negative-segment-id-with-rebound-receipts', negative_segment)
    def bad_matrix():
        rewrite_lines(fixture/'n26-q6-raw.jsonl', lambda rows: rows[0]['logical_rows'].__setitem__(0, 0))
        refresh_materialization_hashes()
    rejected('invalid-physical-matrix-with-rebound-hash', bad_matrix)
    def wrong_count():
        rewrite_lines(fixture/'n26-q6-raw.jsonl', lambda rows: rows[-1].update(weighted_subspaces=rows[-1]['weighted_subspaces']+1))
        refresh_materialization_hashes()
    rejected('false-symplectic-census-with-rebound-hash', wrong_count)
    target = Path(result['raw_path']); old = target.read_bytes(); target.write_bytes(old+b'\n')
    try:
        try:
            run(valid)
        except (AssertionError, ValueError):
            cases.append(dict(name='existing-raw-tamper', passed=True))
        else:
            raise AssertionError('Changed published raw bytes accepted')
    finally:
        target.write_bytes(old)
    summary = dict(passed=True, cases=cases, imported=result,
                   importer_sha256=importer.sha(HERE/'import_level.py'),
                   verifier_sha256=importer.sha(Path(__file__)),
                   native_worker_sha256=importer.sha(worker), native_build_sha256=importer.sha(build),
                   mutable_test_fixture=str(fixture), cluster_jobs_launched=False)
    (a.output/'audit.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(dict(passed=True, cases=len(cases), candidates=result['candidates'], full_orbits=result['full_orbits'])))


if __name__ == '__main__':
    main()
