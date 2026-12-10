"""Verify disjoint length-28 coverage, rebuild cumulative Pareto costs, and issue cutoffs 28 and 29."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

from audit_width import D2,HERE,sha,row_digest,semantic,pareto


def read(p):return json.loads(p.read_bytes())


def encode(v):return (json.dumps(v,separators=(',',':'))+'\n').encode()


def publish(path,blob):
    if path.exists():
        assert sha(path)==hashlib.sha256(blob).hexdigest()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(blob)
    try:os.link(tmp,path)
    finally:tmp.unlink()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frontier',type=Path)
    p.add_argument('--preflight',type=Path)
    a=p.parse_args();assert __debug__
    evidence={}
    def bind(path,expected=None):
        path=path.resolve();v=sha(path)
        if expected is not None:assert v==expected,path
        evidence[str(path.relative_to(D2))]=v
        return v
    def local(s):
        path=Path(s)
        return path if path.is_absolute() else (D2.parent/path if path.parts[0]==D2.name else D2/path)
    result=read(a.frontier);width=HERE/'witnesses.json';w=read(width);bind(width)
    assert w['status']=='PASS' and result['maximum_input_length']==28 and result['exact_distance']==2
    assert len(result['protocols'])==w['witnesses']==result['pareto_triples']
    assert row_digest(result['protocols'])==w['protocol_list_sha256'] and w['optimal_by_independent_forward']+w['optimal_by_final_cut']==w['witnesses']
    prev=D2/'results/through27-certification.json';cert=read(prev);bind(prev)
    prior=D2/'results/frontier-through27.json';bind(prior,cert['evidence']['results/frontier-through27.json'])
    domain=D2/'baseline/tasks27-28.json';bind(domain,result['domain_sha256'])
    domain28={r['index']:r for r in read(domain)['tasks'] if r['n']==28}
    scoped_path=D2/'results/progress-through28-scoped-1021utc.json';scoped=read(scoped_path)
    partpath=D2/'results/frontier-through28-projective-partial.json';partial=read(partpath);bind(partpath)
    bind(scoped_path,partial['ordinary_and_scoped_frontier_sha256'])
    exclusion=scoped['exclusion_certificates'];ep=local(exclusion['path']);bind(ep,exclusion['sha256'])
    proof=exclusion['verification'];bind(local(proof['path']),proof['sha256']);bind(local(proof['verifier_path']),proof['verifier_sha256'])
    excluded={x['task_index'] for x in read(ep)['excluded_tasks']} & domain28.keys()
    assert len(excluded)==scoped['coverage']['28']['proved_excluded_tasks']
    costs=set()
    def add(rows):
        costs.update(semantic(r) for r in rows)
    add(read(prior)['protocols'])
    occupied=set();raw_candidates=0
    for tag,recs in scoped['receipt_inventory'].items():
        i=int(tag)
        if i not in domain28:continue
        assert i not in excluded and recs
        occupied.add(i)
        for j,item in enumerate(recs):
            path=local(item['path']);assert sha(path)==item['sha256']
            if j==0:
                candidates=read(path)['candidates']
                assert all(r['n']==28 for r in candidates)
                raw_candidates+=len(candidates);add(candidates)
    assert occupied|excluded==domain28.keys()-set(scoped['coverage']['28']['missing_tasks'])
    extra=D2/'results/nonunit28-resolved-r34/publication.json';pub=read(extra);bind(extra,partial['grouped_batch_sha256'])
    bind(D2/'verification/projective_nonunit/independent-source-review-final.json',partial['review_sha256'])
    bind(D2/'verification/projective_nonunit/ordinary-level-overlap28.json')
    added=set()
    for key,h in pub['receipts'].items():
        i=int(key);assert i in domain28 and i not in occupied|excluded
        path=extra.parent/f'projective-task-{i:06}.json';assert sha(path)==h;items=read(path)['candidates'];add(items);added.add(i)
    assert added==set(partial['newly_covered_tasks']) and len(added)==pub['tasks']
    occupied|=added
    registry=D2/'verification/unit30_output/prior13-global-aliases.json';al=read(registry);bind(registry)
    assert al['passed'] and len(al['classes'])==len({v['legacy_id'] for v in al['classes'].values()})==135
    assert al['prior_identity_sha256']==bind(D2/'results/unit-high28-v1/identity.json')
    for key,v in al['classes'].items():assert v['primary_id']==key
    for item in result['unit_identities']:
        i=item['task'];assert i not in occupied|excluded and domain28[i]['k']==item['dimension']
        audit=D2/item['independent_audit'];bind(audit,item['independent_audit_sha256'])
        verified=read(audit);assert verified['status']=='PASS' and verified['all_schedules_replayed'] and verified['cross_platform_complete_keys']
        rfile=D2/item['receipt_path'];bind(rfile,item['receipt_sha256']);bind(D2/item['identity_path'],item['identity_sha256'])
        r=read(rfile);assert verified['task']==r['task']==domain28[i] and r['task_complete_for_pareto'];add(r['candidates'])
        occupied.add(i)
    extra_graph=D2/'verification/unit_mid/q10-laptop-graph-pareto-audit.json';graph=read(extra_graph);bind(extra_graph)
    assert graph['status']=='PASS' and graph['all_schedules_replayed'] and graph['cross_platform_complete_keys']
    assert graph['task']==domain28[1098] and graph['physical']==835370 and graph['output_classes']==100063
    catalog=D2/'verification/alternating_catalog9/universe.json';cat=read(catalog);bind(catalog,result['unit9']['catalog_sha256'])
    assert cat['status']=='PASS' and cat['radical_free_classes']==317 and cat['exact_orbit_mass_saturation']
    add(v['protocol'] for v in cat['records'] if v['protocol']['n']==28)
    assert set(domain28)-occupied-excluded=={1097}
    kept=set()
    by=defaultdict(set)
    for oid,n,N,wid in costs:by[oid].add((n,N,wid))
    for oid,points in by.items():
        for c in points:
            if not any(c!=v and all(a<=b for a,b in zip(v,c)) for v in points):kept.add((oid,*c))
    assert len(kept)==len(result['protocols']) and kept=={semantic(r) for r in result['protocols']}
    odd=D2/'verification/length30_31/odd29-dominated.json';comp=read(odd);bind(odd)
    assert comp['status']=='PASS' and comp['new_pareto_triples']==0 and comp['isolated_rows']==len(comp['witnesses'])
    isolated=D2/'results/interval29-layers-n29-8606f6bfae19abac.json';interval=read(isolated);bind(isolated,comp['odd_sha256'])
    for r in interval['protocols']:
        assert any(n<29 and N<=r['N'] and wid<=r['w'] for n,N,wid in by[r['output_id']])
    common=dict(number_of_length28_tasks=len(domain28),logical_exclusions=len(excluded),ordinary_and_scoped_receipts=len(occupied)-len(added)-len(result['unit_identities']),
                projective_nonunit_supplement=len(added),independently_resolved_unit_tasks=len(result['unit_identities']),ordinary_scoped_listed_candidates=raw_candidates,
                exact_pareto_triples=len(kept),exact_output_classes=len(by),minimum_width_proofs=w['witnesses'],length29_covered=comp['isolated_rows'])
    if a.preflight:
        assert not result['complete_for_pareto'] and [v['index'] for v in result['unresolved_tasks']]==[1097]
        publish(a.preflight,encode(dict(status='PASS',remaining_task=1097,provisional_frontier_rows=len(kept),scope='Structural and cost reconstruction before the final ancestry check',counts=common)))
        return
    assert result['complete_for_pareto'] and not result['unresolved_tasks']
    u=result['unit9'];ancestry=local(u['ancestry']);bind(ancestry,u['ancestry_sha256'])
    assert read(ancestry)['status']=='PASS' and u['scope']=='complete for Pareto at n28, k9, unit check'
    bind(D2/'verification/alternating_catalog9/independent-raw-scan.json',u['scan_sha256'])
    bind(D2/'verification/alternating_catalog9/merge_nine.py',result['merger_sha256'])
    global9=D2/'results/alternating-nine-global-pareto.json';globaldata=read(global9)
    assert globaldata['status']=='PASS' and globaldata['complete_for_all_input_lengths'] and globaldata['output_classes']==317;bind(global9)
    occupied.add(1097);assert occupied|excluded==domain28.keys() and not occupied&excluded
    bind(a.frontier);bind(Path(__file__))
    # The odd frontier comparison proves that the identical witnesses form the cumulative length-29 frontier.
    out=D2/'results'
    cut29=dict(result,maximum_input_length=29,maximum_length=29,complete_within_scope=True,
               previous_frontier_sha256=sha(a.frontier),length29_dominance_sha256=sha(odd),
               intrinsic13_global_aliases=str(registry.relative_to(D2)),intrinsic13_global_aliases_sha256=sha(registry))
    path29=out/'frontier-through29.json';publish(path29,encode(cut29))
    cols=['output_id','intrinsic_k','n','N','w','d_Z','error_coefficient','k','r','canonicalization']
    csvbuf=io.StringIO(newline='');writer=csv.DictWriter(csvbuf,fieldnames=cols,extrasaction='ignore');writer.writeheader();writer.writerows(result['protocols'])
    table=out/'table-through29.csv';publish(table,csvbuf.getvalue().encode())
    c28=dict(schema='d2-bounded-classification-certification-v1',status='PASS',maximum_input_length=28,complete_within_scope=True,
             exact_distance=2,minimized_pareto_costs=['n','N','w'],output_equivalence='Nonzero intrinsic output tensor up to CNOT and S',
             protocols=len(kept),intrinsic_output_classes=result['output_classes'],coverage_from_prior_certified_cutoff={'28':dict(common,retained_tasks_covered=len(occupied),complete=True)},
             independent_width_witnesses=w['witnesses'],evidence=dict(evidence))
    c28path=out/'through28-certification.json';publish(c28path,encode(c28))
    bind(c28path);bind(path29);bind(table)
    c29=dict(c28,maximum_input_length=29,coverage_from_prior_certified_cutoff={'29':dict(interval['coverage']['29'],new_cumulative_pareto_triples=0)},evidence=evidence)
    publish(out/'through29-certification.json',encode(c29))
    print(len(occupied),len(excluded),len(kept),result['output_classes'],flush=True)


if __name__=='__main__':main()
