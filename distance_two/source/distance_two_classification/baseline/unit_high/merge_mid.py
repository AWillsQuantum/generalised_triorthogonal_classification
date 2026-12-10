"""Admit independently verified unit sectors into the partial length-28 Pareto frontier."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

D2 = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'baseline'))
from merge import add_frontier
sys.path.insert(0,str(D2/'verification'))
from audit_through25 import pareto, semantic


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--unit', nargs=3, metavar=('PACKAGE','AUDIT','TRUSTED_AUDIT_SHA256'),
                        action='append', required=True)
    args = parser.parse_args()
    assert __debug__ and not args.output.exists()
    parent = read(args.parent)
    assert sha(args.parent) == '45dbe50e863f2f0339ccd0c3f076a36a7ab1df69f9b8a1ff958258aec5a8e153'
    assert parent['schema']=='d2-projective-pareto-interval-v1' and parent['maximum_input_length']==28
    domain_path = D2/'baseline/tasks27-28.json'
    assert parent['domain_sha256']==sha(domain_path)
    domain = read(domain_path)
    unresolved = {t['index']:t for t in parent['unresolved_tasks']}
    assert len(unresolved)==len(parent['unresolved_tasks'])
    rows = list(parent['protocols'])
    admissions = []
    for pkg, audit_path, trusted in args.unit:
        folder = Path(pkg).resolve()
        audit_path = Path(audit_path).resolve()
        assert sha(audit_path)==trusted
        audit = read(audit_path)
        assert audit['status']=='PASS' and audit['all_schedules_replayed'] and audit['cross_platform_complete_keys']
        task=audit['task'];k=task['k'];idx=task['index']
        assert (task['n'],task['r'])==(28,1) and domain['tasks'][idx]==unresolved[idx]==task
        identity_path=folder/'identity.json'
        receipt_path=folder/f'unit{k}-pareto-task.json'
        for path in (identity_path,receipt_path):
            assert sha(path)==audit['evidence'][str(path.relative_to(D2))]
        receipt=read(receipt_path);identity=read(identity_path)
        assert receipt['task']==task and receipt['task_complete_for_pareto']
        assert receipt['identity_sha256']==sha(identity_path) and receipt['domain_sha256']==sha(domain_path)
        assert receipt['projective_census']['nonzero_representatives']==audit['physical']
        assert receipt['coverage']['exact_output_classes']==audit['output_classes']==len(identity['classes'])
        assert sorted(x['output_id'] for x in identity['classes'].values())==sorted(x['output_id'] for x in receipt['candidates'])
        for row in receipt['candidates']:
            assert row['k']==row['intrinsic_k']==k and row['n']==28 and row['r']==1 and row['N']==row['w']==k+1
            rows.append(dict(row,source_task=idx))
        del unresolved[idx]
        admissions.append(dict(task=idx,dimension=k,classes=audit['output_classes'],physical=audit['physical'],
                               identity_path=str(identity_path.relative_to(D2)),identity_sha256=sha(identity_path),
                               receipt_path=str(receipt_path.relative_to(D2)),receipt_sha256=sha(receipt_path),
                               independent_audit=str(audit_path.relative_to(D2)),independent_audit_sha256=trusted))
    frontier={}
    for row in rows:
        add_frontier(frontier,row)
    kept=sorted((r for group in frontier.values() for r in group),key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    assert {semantic(r) for r in kept}==pareto(rows) and len(kept)==len(pareto(rows))
    result=dict(schema='d2-partial-pareto-with-verified-unit-sectors-v1',exact_distance=2,maximum_input_length=28,
                parent_frontier_sha256=sha(args.parent),domain_sha256=sha(domain_path),complete_for_pareto=not unresolved,
                full_isotropic_census_claim=False,output_identity=parent['output_identity'],unit_identities=admissions,
                unresolved_tasks=[unresolved[i] for i in sorted(unresolved)],verified_unit_physical=sum(r['physical'] for r in admissions),
                output_classes=len({r['output_id'] for r in kept}),pareto_triples=len(kept),protocols=kept,
                merger_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(result['pareto_triples'],result['output_classes'],sorted(unresolved),flush=True)


if __name__=='__main__':
    main()
