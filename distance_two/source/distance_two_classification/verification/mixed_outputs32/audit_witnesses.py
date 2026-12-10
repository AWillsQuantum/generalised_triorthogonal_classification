"""Verify physical flags, execution schedules and optimal widths for sector witnesses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def verify_width(row):
    threshold = row['w'] - 1
    command = [str(D2 / 'verification/width-forward'), '--outputs', str(row['k']),
               '--threshold', str(threshold), '--max-states', '5000000']
    result = subprocess.run(command, text=True, capture_output=True, check=True, timeout=600,
                            input='\n'.join(row['generator_matrix_rows']) + '\n')
    decision = json.loads(result.stdout)
    assert decision['status'] == 'NO' and decision['threshold'] == threshold
    return [row['output_id'], row['N'], row['w'], decision]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    assert __debug__ and not args.output.exists() and args.workers > 0
    source = HERE / 'physical_schedule.cpp'
    with (gzip.open(args.input, 'rt') if args.input.suffix == '.gz' else args.input.open()) as file:
        document = json.load(file)
    rows = document['candidates'] if 'candidates' in document else document['protocols']
    keys = {(r['output_id'], r['n'], r['N'], r['w']) for r in rows}
    assert len(keys) == len(rows) and len(rows) > 0
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        native = Path(tmp) / 'physical-schedule'
        subprocess.run(['c++', '-std=c++20', '-O3', str(source), '-o', str(native)], check=True)
        with tempfile.TemporaryFile(mode='w+', dir=tmp) as inputs:
            for row in rows:
                n, k, timing = row['n'], row['k'], row['schedule']
                masks = row['logical_rows'] + row['check_rows']
                execution = timing['rows_in_execution_order']
                assert row['N'] == k + row['r'] == len(masks) == len(execution)
                assert row['w'] == timing['width'] and row['w'] >= k + 1
                assert [x[::-1] for x in row['generator_matrix_rows']] == [format(x, f'0{n}b') for x in masks]
                assert len(timing['order_1based']) == len(timing['live_rows']) == n
                assert all(len(x) == n and set(x) <= {'0','1'} for x in execution)
                values = [n, k, row['r'], row['d_Z'], row['error_coefficient'], row['intrinsic_k'],
                          *masks, row['w'], *timing['order_1based'], *timing['live_rows'],
                          *(int(x[::-1], 2) for x in execution)]
                inputs.write(' '.join(map(str, values)) + '\n')
            inputs.seek(0)
            assert int(subprocess.check_output([str(native)], stdin=inputs)) == len(rows)
        native_hash = sha(native)
    work = [r for r in rows if r['w'] > r['k'] + 1]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        decisions = list(pool.map(verify_width, work))
    result = dict(status='PASS', physical_witnesses=len(rows), exact_by_final_cut=len(rows)-len(work),
                  exact_by_forward_exclusion=len(work), decisions=decisions, input_sha256=sha(args.input),
                  native_source_sha256=sha(source), native_binary_sha256=native_hash,
                  forward_solver_sha256=sha(D2 / 'verification/width-forward'), auditor_sha256=sha(Path(__file__)))
    args.output.write_bytes(gzip.compress(json.dumps(result, separators=(',', ':')).encode(), mtime=0))
    print(len(rows), len(work), flush=True)


if __name__ == '__main__':
    main()
