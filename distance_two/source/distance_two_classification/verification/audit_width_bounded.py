"""Independent exact widths from unit-check rank proof or bounded forward search."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from audit_cutoff import verify_matrix


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(row):
    return row['output_id'], row['n'], row['N'], row['k'], row['w'], tuple(row['generator_matrix_rows'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('frontier', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--reuse', type=Path, nargs=2, action='append', default=[])
    p.add_argument('--width-solver', type=Path, default=Path(__file__).with_name('width-forward'))
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to replace a witness audit')
    frontier = json.loads(a.frontier.read_text()); prior = {}; evidence = {}
    for path, audit_path in a.reuse:
        records = json.loads(path.read_text()); audit = json.loads(audit_path.read_text())
        assert audit['frontier_sha256'] == sha(path)
        assert audit['protocols_verified'] == len(records['protocols'])
        decisions = {(d['output_id'], d['n'], d['N'], d['threshold']): d for d in audit['decisions']}
        for row in records['protocols']:
            pair = [decisions[row['output_id'], row['n'], row['N'], bound] for bound in (row['w']-1, row['w'])]
            assert [d['status'] for d in pair] == ['NO', 'YES']
            prior[key(row)] = (pair, str(audit_path))
        evidence[str(path)] = sha(path); evidence[str(audit_path)] = sha(audit_path)
    output = []; counts = Counter()
    for row in frontier['protocols']:
        verify_matrix(row)
        identity = dict(output_id=row['output_id'], n=row['n'], N=row['N'])
        unit = row['r'] == 1 and row['generator_matrix_rows'][-1] == '1'*row['n']
        if unit:
            assert row['w'] == row['N'] == row['k']+1
            method = 'unit_check_last_input_rank'
            output.append(dict(**identity, threshold=row['w']-1, status='NO', proof_method=method,
                proof='For every column ordering, at the last input rank(G_prefix)=N and rank(H_suffix)=r=1, so live rank is N.'))
            output.append(dict(**identity, threshold=row['w'], status='YES', proof_method='independent_literal_schedule_replay',
                width_of_order=row['w'], order_1based=row['schedule']['order_1based']))
        elif key(row) in prior:
            pair, path = prior[key(row)]; method = 'reused_exact_matrix_forward_search'
            for decision in pair:
                output.append(dict(decision, proof_method=method, reused_audit=path))
        else:
            method = 'fresh_forward_search'
            for bound, expected in ((row['w']-1, 'NO'), (row['w'], 'YES')):
                answer = json.loads(subprocess.check_output([str(a.width_solver), '--outputs', str(row['k']),
                    '--threshold', str(bound), '--max-states', '5000000'],
                    input='\n'.join(row['generator_matrix_rows'])+'\n', text=True))
                assert answer['status'] == expected, (row['output_id'], answer)
                output.append(dict(identity, **answer, proof_method=method))
        counts[method] += 1
    result = dict(scope='All listed physical witnesses and exact compressed widths',
                  frontier_sha256=sha(a.frontier), protocols_verified=len(frontier['protocols']),
                  width_solver_sha256=sha(a.width_solver), proof_methods=dict(counts),
                  no_unknown_decisions_accepted=True, evidence=evidence,
                  verifier_sha256=sha(Path(__file__)),
                  physical_verifier_sha256=sha(Path(__file__).with_name('audit_cutoff.py')), decisions=output)
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(protocols_verified=result['protocols_verified'], proof_methods=result['proof_methods'])))


if __name__ == '__main__':
    main()
