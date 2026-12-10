"""Publish a CSV table only from a hash-bound, certified bounded frontier."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('frontier', type=Path)
    p.add_argument('certification', type=Path)
    p.add_argument('output_directory', type=Path)
    a = p.parse_args()
    frontier = json.loads(a.frontier.read_text())
    certificate = json.loads(a.certification.read_text())
    task_root = Path(__file__).resolve().parents[1]
    assert any((task_root/name).resolve() == a.frontier.resolve() and value == sha(a.frontier)
               for name, value in certificate['evidence'].items())
    cutoff = certificate['maximum_input_length']; rows = frontier['protocols']
    assert certificate['exact_distance'] == 2 and certificate['protocols'] == len(rows)
    assert all(row['n'] <= cutoff and row['d_Z'] == 2 for row in rows)
    a.output_directory.mkdir(parents=True, exist_ok=True)
    table = a.output_directory/f'table-through{cutoff}.csv'
    manifest = a.output_directory/f'table-through{cutoff}.json'
    if table.exists() or manifest.exists():
        raise ValueError('Refusing to overwrite a published table')
    columns = ['output_id', 'intrinsic_k', 'n', 'N', 'w', 'd_Z', 'error_coefficient', 'k', 'r', 'canonicalization']
    with table.open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=columns)
        writer.writeheader()
        writer.writerows({key: row[key] for key in columns} for row in rows)
    reread = list(csv.DictReader(table.open()))
    assert len(reread) == len(rows)
    assert [(r['output_id'], int(r['n']), int(r['N']), int(r['w'])) for r in reread] == [
        (r['output_id'], r['n'], r['N'], r['w']) for r in rows]
    record = dict(schema='d2-certified-bounded-table-v1', maximum_input_length=cutoff,
                  exact_distance=2, rows=len(rows), intrinsic_output_classes=len({r['output_id'] for r in rows}),
                  output_equivalence='CNOT and S on the nonzero intrinsic output tensor',
                  minimized_pareto_costs=['n', 'N', 'w'],
                  comparison_scope=f'All classified protocols at exact distance two and input length at most {cutoff}',
                  column_meanings=dict(output_id='Full canonical tensor identifier', intrinsic_k='Intrinsic output dimension',
                      n='Input T count', N='Uncompressed footprint, physical k+r', w='Exact minimum compressed footprint',
                      d_Z='Exact Z distance', error_coefficient='Number of undetected weight-two errors',
                      k='Physical logical dimension, including tensor radical', r='Check-space dimension',
                      canonicalization='Versioned canonical tensor scheme'),
                  evidence={str(path): sha(path) for path in (a.frontier, a.certification, table, Path(__file__))})
    manifest.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(dict(maximum_input_length=cutoff, rows=len(rows), csv=str(table), manifest=str(manifest))))


if __name__ == '__main__':
    main()
