"""Resolve an indexed partial set of complete projective levels against physical matrices."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2 / 'baseline/projective_nonunit'))
from resolve import one
from capture import encoded, publish, sha
sys.path.insert(0, str(D2 / 'baseline/indexed_domain'))
from domain import Domain


def read(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--maximum-candidates', type=int)
    p.add_argument('--verify-only', action='store_true')
    args = p.parse_args()
    assert __debug__ and args.workers > 0
    src = args.snapshot.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    assert src.name == 'wide-' + sha(src/'manifest.sha256')[:16]
    for line in (src/'manifest.sha256').read_text().splitlines():
        digest, name = line.split()
        assert sha(src/name) == digest
    plan = read(src/'plan.json')
    n = plan['n']
    sel = D2 / f'data/selected{n}-complete'
    selection = read(sel/'publication.json')
    audit_path = D2 / 'verification/indexed_domain/selected32-33-audit.json'
    assert sha(audit_path) == plan['selection_audit_sha256'] == '25e3eb88a34836b86822fe5fc8bd992c8b19c5af099babb04072ea44be07def3'
    audit = next(d for d in read(audit_path)['lengths'] if d['n'] == n)
    assert sha(sel/'publication.json') == audit['selection_publication_sha256']
    assert sha(sel/'groups.jsonl') == audit['selection_groups_sha256']
    selected_tasks = {t['task']['index']: t['task'] for line in (sel/'groups.jsonl').open()
                      for t in json.loads(line)['task_packets']}
    assert len(selected_tasks) == plan['retained'] == audit['retained_tasks']
    tensor = D2 / 'baseline/length30_31/build-local/tensor-worker-length31'
    native = HERE / 'build-local/raw-projective-wide'
    assert sha(native) == read(src/'controls-v1.json')['workers'][native.name]
    for binary in (native, tensor):
        assert sha(binary) == read(binary.with_suffix('.build.json'))['binary_sha256']
    sha_native = sha(native)
    sha_build = sha(native.with_suffix('.build.json'))
    sha_capture = sha(src/'capture.py')
    domain_hash = selection['scientific_domain_sha256']
    summary = dict(domain_sha256=domain_hash, tensor_sha256=sha(tensor))
    inputs = []
    seen = set()
    raw_count = raw_candidates = 0
    with Domain(D2/f'data/tasks{n}-indexed',domain_hash,audit['index_manifest_sha256']) as domain:
        for lane_name, spec in plan['lanes'].items():
            path = src/(lane_name+'.json')
            lane = read(path)
            lane_hash = sha(path)
            assert lane['domain_sha256'] == domain_hash and lane['publication_sha256'] == audit['selection_publication_sha256']
            base = D2 / 'results'
            if spec['site'] != 'laptop':
                base /= 'laptop'
            raw = base/(src.name+'-'+lane_name)
            for group in lane['groups']:
                h = group['check_space_id']
                folder = raw/h
                proof_file = folder/'complete.json'
                if not proof_file.exists():
                    continue
                proof = read(proof_file)
                v = proof['inputs']
                assert proof['schema'] == 'd2-coincident-column-projective-levels-v1'
                assert v['check_space_id'] == h and v['n'] == n and v['domain_sha256'] == domain_hash
                assert v['binary_sha256'] == sha_native and v['build_sha256'] == sha_build
                assert v['driver_sha256'] == sha_capture and v['lane_sha256'] == lane_hash
                assert v['required_tasks'] == group['tasks'] and v['target_k'] == max(t['k'] for t in group['tasks'])
                assert set(proof['levels']) == {f'q{k:02}.jsonl' for k in range(1, v['target_k']+1)}
                for task in group['tasks']:
                    idx = task['index']
                    assert task == domain.lookup(idx) == selected_tasks[idx]
                    assert task['check_rows'] == v['check_rows'] and task['r'] > 1 and task['supported']
                    assert idx not in seen
                    seen.add(idx)
                    file = folder / ('q%02d.jsonl' % task['k'])
                    data = file.read_bytes()
                    assert hashlib.sha256(data).hexdigest() == proof['levels'][file.name]
                    count = json.loads(data.rstrip().rsplit(b'\n', 1)[-1])['nonzero_representatives']
                    raw_count += 1
                    raw_candidates += count
                    if args.maximum_candidates is not None and count > args.maximum_candidates:
                        continue
                    dest = out / f'projective-task-{idx:06}.json'
                    if args.verify_only and not dest.exists():
                        continue
                    inputs.append((task,raw,out,tensor,summary,args.verify_only or dest.exists()))
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        resolved = list(pool.map(one, inputs, chunksize=8))
    counts = {str(i): [h, count] for i,h,count in sorted(resolved)}
    certificate = dict(schema='d2-indexed-projective-resolved-subset-v1', n=n, domain_sha256=domain_hash,
                snapshot=src.name, snapshot_manifest_sha256=sha(src/'manifest.sha256'),
                selection_audit_sha256=sha(audit_path), binary_sha256=sha(native), tensor_sha256=sha(tensor),
                resolver_sha256=sha(Path(__file__)), single_task_resolver_sha256=sha(D2/'baseline/projective_nonunit/resolve.py'),
                retained=plan['retained'], required_nonunit=plan['nonunit_tasks'], raw_tasks_inspected=raw_count,
                raw_candidates_inspected=raw_candidates, resolved_tasks=len(counts),
                resolved_candidates=sum(c for _,c in counts.values()), receipts=counts)
    blob = encoded(certificate)
    name = 'resolved-' + hashlib.sha256(blob).hexdigest()[:16] + '.json'
    publish(out/name, blob)
    print(name, raw_count, len(counts), certificate['resolved_candidates'], flush=True)


if __name__ == '__main__':
    main()
