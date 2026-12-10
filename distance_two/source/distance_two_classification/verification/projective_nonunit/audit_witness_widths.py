"""Check a projective frontier's winning widths by the last-column bound or forward search."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from audit_cutoff import verify_matrix


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(row, solver):
    verify_matrix(row)
    k, width = row['k'], row['w']
    assert width >= k + 1
    record = dict(output_id=row['output_id'], n=row['n'], N=row['N'], w=width,
                  task=row['source_task'], ordinal=row['source_ordinal'])
    if width == k + 1:
        return dict(record, lower_bound='last_input_rank')
    payload = '\n'.join(row['generator_matrix_rows']) + '\n'
    run = subprocess.run([str(solver), '--outputs', str(k), '--threshold', str(width - 1),
                          '--max-states', '5000000'], input=payload, text=True,
                         capture_output=True, check=True, timeout=120)
    result = json.loads(run.stdout)
    assert result['status'] == 'NO', (record, result)
    return dict(record, lower_bound='forward_search', decision=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frontier', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    assert __debug__ and args.workers > 0 and not args.output.exists()
    frontier = json.loads(args.frontier.read_bytes())
    assert frontier['complete'] and frontier['exact_distance'] == 2
    solver = HERE.parent / 'width-forward'
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(lambda row: verify(row, solver), frontier['protocols']))
    forward = sum(r['lower_bound'] == 'forward_search' for r in records)
    assert len(records) == frontier['pareto_triples']
    result = dict(status='PASS', length=frontier['isolated_length'], witnesses=len(records),
                  final_cut_lower_bounds=len(records)-forward, forward_searches=forward,
                  frontier_sha256=digest(args.frontier), verifier_sha256=digest(Path(__file__)),
                  forward_worker_sha256=digest(solver), records=records)
    args.output.write_text(json.dumps(result, separators=(',', ':'))+'\n')
    print(len(records), forward, flush=True)


if __name__ == '__main__':
    main()
