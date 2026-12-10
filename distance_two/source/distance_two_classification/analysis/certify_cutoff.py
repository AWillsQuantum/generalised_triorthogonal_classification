"""Issue a bounded-cutoff certificate after the separate chain/width audit passes."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('frontier', type=Path)
    p.add_argument('audit', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--evidence', type=Path, action='append', default=[])
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to overwrite an existing certificate')
    audit = json.loads(a.audit.read_text()); frontier = json.loads(a.frontier.read_text())
    assert audit['schema'] == 'd2-independent-cutoff-chain-audit-v1' and audit['status'] == 'PASS'
    assert audit['exact_distance'] == 2 and audit['pareto_costs'] == ['n', 'N', 'w']
    assert audit['protocols'] == len(frontier['protocols'])
    paths = {a.frontier.resolve(), a.audit.resolve(), Path(__file__).resolve()}
    frontier_bound = False
    for section in ('evidence', 'supplementary_proofs', 'previous_certification_chain'):
        for name, expected in audit[section].items():
            path = Path(name).resolve()
            assert sha(path) == expected, name
            paths.add(path)
            frontier_bound |= path == a.frontier.resolve()
    assert frontier_bound and all(row['n'] <= audit['maximum_input_length'] for row in frontier['protocols'])
    paths.update(path.resolve() for path in a.evidence)
    for path in paths:
        assert path.is_relative_to(ROOT), path
    evidence = {str(path.relative_to(ROOT)): sha(path) for path in sorted(paths)}
    result = dict(schema='d2-bounded-classification-certification-v1',
                  maximum_input_length=audit['maximum_input_length'], exact_distance=2,
                  complete_within_scope=True, protocols=audit['protocols'],
                  intrinsic_output_classes=audit['intrinsic_output_classes'],
                  minimized_pareto_costs=['n', 'N', 'w'], output_equivalence=audit['output_equivalence'],
                  coverage_from_prior_certified_cutoff=audit['coverage'],
                  independent_width_witnesses=audit['protocols'],
                  completion_basis='Complete check/logical domains, verified exclusions, complete task receipts, independent Pareto reconstruction and physical/optimal-width audit',
                  evidence=evidence)
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(certificate=str(a.output), maximum_input_length=result['maximum_input_length'],
                         protocols=result['protocols'], intrinsic_output_classes=result['intrinsic_output_classes'])))


if __name__ == '__main__':
    main()
