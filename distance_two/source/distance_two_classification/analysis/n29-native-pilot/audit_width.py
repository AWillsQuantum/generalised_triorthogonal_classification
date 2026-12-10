"""Independently prove each pilot candidate's width using the forward solver."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT.parent/'research/verification'))
from width import schedule


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=HERE/'results')
    p.add_argument('--width-solver', type=Path, default=ROOT/'verification/width-forward')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to replace an existing audit')
    records = []
    for receipt in sorted(a.results.glob('task-*-orbits.json')):
        for index, candidate in enumerate(json.loads(receipt.read_text())['candidates']):
            decisions = []
            for threshold, expected in ((candidate['w']-1, 'NO'), (candidate['w'], 'YES')):
                run = subprocess.run([str(a.width_solver), '--outputs', str(candidate['k']),
                                      '--threshold', str(threshold), '--max-states', '5000000'],
                                     input='\n'.join(candidate['generator_matrix_rows'])+'\n',
                                     text=True, capture_output=True, check=True, timeout=60)
                result = json.loads(run.stdout)
                assert result['status'] == expected
                if expected == 'YES':
                    assert schedule(candidate['generator_matrix_rows'], candidate['k'], result['order_1based'])['width'] == candidate['w']
                decisions.append(result)
            records.append(dict(receipt=str(receipt), receipt_sha256=digest(receipt),
                                candidate_index=index, output_id=candidate['output_id'],
                                n=candidate['n'], N=candidate['N'], w=candidate['w'], decisions=decisions))
    output = dict(status='PASS', candidates_verified=len(records), independent_forward_width_optimality=True,
                  width_solver_sha256=digest(a.width_solver), verifier_sha256=digest(Path(__file__)), records=records)
    a.output.write_text(json.dumps(output, indent=2)+'\n')
    print(f'Independent forward width audit PASS: {len(records)} witnesses')


if __name__ == '__main__':
    main()
