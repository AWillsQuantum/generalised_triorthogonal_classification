"""Byte comparison against frozen n28 marked layers and bounds checks for n29."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'baseline'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--old-worker', type=Path, default=BASE/'marked_layers/production-build-final/raw-worker-layers')
    p.add_argument('--new-worker', type=Path, default=BASE/'marked_layer_n29/build/raw-worker-layers-n29')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to replace existing regression evidence')
    source = BASE/'marked_layers'
    variant = BASE/'marked_layer_n29'
    for name in ('marked_code_canonical.cpp', 'marked_code_canonical.hpp'):
        assert (source/name).read_bytes() == (variant/name).read_bytes()
    expected = (source/'raw_worker_layers.cpp').read_text().replace('n > 28', 'n > 29').replace(
        'Usage: raw-prefix-worker-q13 n maximum_logical_dimension check_rows...',
        'Usage: raw-worker-layers-n29 n maximum_logical_dimension check_rows...')
    assert (variant/'raw_worker_layers.cpp').read_text() == expected
    small = json.loads((BASE/'check-spaces-through16.json').read_text())
    complete = json.loads((ROOT/'data/check-spaces-through30.json').read_text())
    cases = [dict(n=h['n'], maximum_q=h['n']//2-h['r']+1, checks=h['check_rows'], family='complete-small')
             for h in small['check_spaces']]
    for n in range(17, 29):
        possible = [h for h in complete['check_spaces'] if h['n'] == n]
        if not possible:
            continue
        h = possible[0]
        cases.append(dict(n=n, maximum_q=min(3, n//2-h['r']), checks=h['check_rows'], family='higher-length'))
    report = []
    for case in cases:
        for threads in (1, 2):
            env = dict(os.environ, D2_PREFIX_THREADS=str(threads))
            started = time.monotonic()
            outputs = []
            for worker in (a.old_worker, a.new_worker):
                run = subprocess.run([str(worker), str(case['n']), str(case['maximum_q']), *map(str, case['checks'])],
                                     env=env, check=True, capture_output=True, timeout=60)
                outputs.append(run.stdout)
            assert outputs[0] == outputs[1], case
            records = [json.loads(line) for line in outputs[0].splitlines()]
            report.append(dict(**case, threads=threads,
                               levels=sum(row['kind']=='census' for row in records),
                               candidates=sum(row['kind']=='raw_candidate' for row in records),
                               stdout_sha256=hashlib.sha256(outputs[0]).hexdigest(),
                               seconds=time.monotonic()-started))
    domain = json.loads((BASE/'tasks29.json').read_text())
    assert all(0 < row < 1 << 29 for h in domain['check_spaces'] for row in h['check_rows'])
    assert max(len(h['check_rows']) for h in domain['check_spaces']) == 7
    assert max(t['k'] for t in domain['tasks']) == 10
    assert max(t['k']+t['r'] for t in domain['tasks']) == 14
    sample = domain['check_spaces'][0]['check_rows']
    for n, q in ((0, 1), (30, 1), (29, 0), (29, 14)):
        run = subprocess.run([str(a.new_worker), str(n), str(q), *map(str, sample)],
                             capture_output=True, timeout=5)
        assert run.returncode != 0 and not run.stdout
    run = subprocess.run([str(a.old_worker), '29', '1', *map(str, sample)], capture_output=True, timeout=5)
    assert run.returncode != 0 and not run.stdout
    result = dict(status='PASS', scope='All small-domain levels through16 plus one check at each available length17–28; threads1 and2',
                  byte_identical=True, compared_runs=len(report), compared_levels=sum(x['levels']for x in report),
                  source_change_exactly_cap_and_usage=True, all_n29_source_masks_in_range=True,
                  maximum_input_n=29, maximum_task_N=14, maximum_task_k=10,
                  binary_sha256={str(w):digest(w)for w in (a.old_worker,a.new_worker)},
                  domain_sha256=digest(BASE/'tasks29.json'), verifier_sha256=digest(Path(__file__)), checks=report)
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='checks'}))


if __name__ == '__main__':
    main()
