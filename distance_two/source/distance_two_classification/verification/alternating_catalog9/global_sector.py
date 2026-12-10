"""Certify the unrestricted three-cost frontier for all intrinsic-nine alternating outputs."""
import argparse
from collections import Counter
import json
from pathlib import Path

from verify_catalog import D2, HERE, read, sha, verify_matrix
from scan_buckets import PROOF, RAW


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ancestry',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args();assert __debug__ and not args.output.exists()
    evidence={}
    def bind(p):
        p=p.resolve();evidence[str(p.relative_to(D2))]=sha(p)
        return evidence[str(p.relative_to(D2))]
    cat_path=HERE/'universe.json'
    cat=read(cat_path)
    assert cat['status']=='PASS' and cat['exact_orbit_mass_saturation'] and cat['represented_forms']==2**84
    assert cat['radical_free_classes']==317
    scan=read(HERE/'independent-raw-scan.json');bind(HERE/'independent-raw-scan.json')
    assert scan['status']=='PASS' and scan['catalog_sha256']==bind(cat_path)
    assert scan['matched_targets']==[] and scan['targets']==cat['through28_classes_needing_physical_test']==[35,49,53]
    a=read(args.ancestry);bind(args.ancestry)
    anchor=D2/'verification/projective_stream/n28-q10-audit.json'
    assert a['status']=='PASS' and a['anchor_k']==10 and a['anchor_audit_sha256']==bind(anchor) and read(anchor)['status']=='PASS'
    assert a['target_proof_sha256']==scan['proof_sha256']==PROOF
    end=next(v for v in a['levels'] if v['n']==28 and v['k']==9)
    assert end['raw_sha256']==scan['raw_sha256']==RAW and end['projective_orbits']==end['nonzero_orbits']==scan['physical_matrices']
    lb_path=HERE/'form53-lower-bound.json';lb=read(lb_path);bind(lb_path)
    assert lb['status']=='PASS' and lb['witness_length']==lb['coset_weight_lower_bound']==32
    assert lb['catalog_sha256']==sha(cat_path) and lb['minrank_source_sha256']==bind(HERE/'source/lb_lvl6.cpp')
    prior_path=D2/'results/frontier-through27.json'
    cert_path=D2/'results/through27-certification.json'
    cert=read(cert_path);bind(cert_path)
    assert cert['complete_within_scope'] and cert['evidence']['results/frontier-through27.json']==bind(prior_path)
    prior={}
    for r in read(prior_path)['protocols']:
        if r['intrinsic_k']==9:
            prior.setdefault(r['output_id'],[]).append(r)
    for path in ('PROOF.md','STRICT_EVEN.md','forced-pair-controls.json'):
        bind(D2/'verification/alternating_reduction'/path)
    assert read(D2/'verification/alternating_reduction/forced-pair-controls.json')['status']=='PASS'
    present=set();rows=[];hist=Counter()
    for entry in cat['records']:
        w=entry['protocol'];oid=w['output_id'];tag=entry['catalog_entry'];assert oid not in present;present.add(oid)
        if oid in prior:
            row=min(prior[oid],key=lambda v:(v['n'],v['N'],v['w']))
            assert row['n']<=26 and row['N']==row['w']==10
        else:
            row=w
            assert row['n']==(32 if tag==53 else 30 if tag in [35,49] else 28)
            if tag==53:assert oid==lb['output_id']
        verify_matrix(row)
        assert row['n']%2==0 and row['N']==row['w']==10 and row['d_Z']==2 and row['intrinsic_k']==9
        hist[row['n']]+=1;rows.append(dict(row,catalog_entry=tag))
    assert len(rows)==317 and sum(x for n,x in hist.items() if n<28)==280 and [hist[i] for i in (28,30,32)]==[34,2,1]
    result=dict(schema='d2-global-alternating-intrinsic9-v1',status='PASS',complete_for_all_input_lengths=True,
                intrinsic_dimension=9,exact_distance=2,output_equivalence='CNOT and S',minimized_costs=['n','N','w'],
                output_classes=len(rows),pareto_triples=len(rows),minimum_lengths=hist,protocols=rows,
                source_sha256=sha(Path(__file__)),evidence=evidence)
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(rows),sorted(hist.items()),flush=True)


if __name__=='__main__':main()
