"""Admit verified witnesses and, with complete ancestry, certify the nine-logical-row Pareto task."""
import argparse
import json
from pathlib import Path
import sys

from verify_catalog import D2, HERE, read, sha
from scan_buckets import PROOF, RAW
sys.path.insert(0,str(D2/'baseline'));from merge import add_frontier
sys.path.insert(0,str(D2/'verification'));from audit_through25 import pareto, semantic
from audit_cutoff import verify_matrix


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--parent-sha256',required=True)
    p.add_argument('--ancestry',type=Path);p.add_argument('--ancestry-sha256')
    a=p.parse_args();assert __debug__ and not a.output.exists() and sha(a.parent)==a.parent_sha256
    parent=read(a.parent);assert parent['maximum_input_length']==28 and parent['exact_distance']==2
    assert parent['schema']=='d2-partial-pareto-with-verified-unit-sectors-v1'
    domain=D2/'baseline/tasks27-28.json';assert parent['domain_sha256']==sha(domain)
    missing={t['index']:t for t in parent['unresolved_tasks']}
    task=missing[1097];assert task==read(domain)['tasks'][1097] and (task['n'],task['k'],task['r'])==(28,9,1)
    cal=HERE/'universe.json';cat=read(cal)
    assert cat['status']=='PASS' and cat['exact_orbit_mass_saturation'] and cat['represented_forms']==1<<84
    assert cat['radical_free_classes']==317
    ids=set();members={};rows=list(parent['protocols']);positives=0
    for entry in cat['records']:
        row=entry['protocol'];oid=row['output_id'];assert oid not in ids;ids.add(oid);members[entry['catalog_entry']]=row
        if row['n']==28:
            verify_matrix(row)
            rows.append(dict(row,source_task=1097,catalog_entry=entry['catalog_entry']))
            positives+=1
    evidence=dict(catalog_sha256=sha(cal),scope='positive physical witnesses')
    if a.ancestry is not None:
        assert a.ancestry_sha256 and sha(a.ancestry)==a.ancestry_sha256
        ancestry=read(a.ancestry)
        assert ancestry['status']=='PASS' and ancestry['target_proof_sha256']==PROOF
        last=next(d for d in ancestry['levels'] if d['k']==9 and d['n']==28)
        assert last['proof_sha256']==PROOF and last['raw_sha256']==RAW
        earlier=D2/'verification/projective_stream/n28-q10-audit.json'
        assert ancestry['anchor_k']==10 and ancestry['anchor_audit_sha256']==sha(earlier) and read(earlier)['status']=='PASS'
        scan=HERE/'independent-raw-scan.json';sc=read(scan)
        assert sc['status']=='PASS' and sc['physical_matrices']==last['nonzero_orbits']==last['projective_orbits']
        assert sc['raw_sha256']==RAW and sc['proof_sha256']==PROOF and sc['catalog_sha256']==sha(cal)
        assert sc['matched_targets']==[] and sc['targets']==cat['through28_classes_needing_physical_test']
        prior=D2/'results/frontier-through27.json';cert=D2/'results/through27-certification.json'
        assert read(cert)['evidence']['results/frontier-through27.json']==sha(prior)
        small=D2/'verification/alternating_mass/independent-group-orders-through8.json'
        assert read(small)['status']=='PASS' and read(small)['exact_graph_orders_independently_recomputed']
        by_output={}
        for old in rows:
            if old['intrinsic_k']==9:by_output.setdefault(old['output_id'],[]).append(old)
        for tag,r in members.items():
            if tag not in sc['targets']:
                assert any(old['output_id']==r['output_id'] and old['n']<=28 and old['N']==old['w']==10 for old in by_output.get(r['output_id'],[]))
        del missing[1097]
        evidence.update(scope='complete for Pareto at n28, k9, unit check',ancestry=str(a.ancestry.resolve().relative_to(D2)),
                        ancestry_sha256=sha(a.ancestry),scan_sha256=sha(scan),old_frontier_sha256=sha(prior),
                        old_certificate_sha256=sha(cert),lower_dimensional_mass_sha256=sha(small))
    else: assert not a.ancestry_sha256
    front={}
    for r in rows:add_frontier(front,r)
    survivors=sorted((r for g in front.values() for r in g),key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    assert {semantic(r) for r in survivors}==pareto(rows)
    result=dict(parent, schema='d2-pareto-with-nine-dimensional-catalog-v1',parent_frontier_sha256=sha(a.parent),
                unit9=evidence,admitted_catalog_witnesses=positives,unresolved_tasks=[missing[i] for i in sorted(missing)],
                complete_for_pareto=not missing,output_classes=len(front),pareto_triples=len(survivors),protocols=survivors,
                merger_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(survivors),len(front),sorted(missing))


if __name__=='__main__':main()
