"""Assemble the nonzero-diagonal frontier through 33 from complete physical sector coverage."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from group_raw import read, sha
from odd_winners import readgz


HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]


def serialized(row):
    return json.dumps(row,sort_keys=True,separators=(',',':')).encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('sector32','domain','previous_widths','destination'):
        parser.add_argument(field,type=Path)
    parser.add_argument('--workers',type=int,default=3)
    a=parser.parse_args()
    assert __debug__ and not a.destination.exists()
    base=D2/'results/nonzero-diagonal-through31'
    previous=read(base/'certificate.json');old=readgz(base/'frontier.json.gz')['protocols']
    assert previous['complete_within_scope'] and previous['maximum_input_length']==31
    assert sha(base/'frontier.json.gz')==previous['frontier_sha256'] and len(old)==previous['pareto_triples']
    result=read(a.sector32/'certificate.json');domain=read(a.domain)
    assert domain['status']=='PASS' and domain['n']==32 and not domain['physical_streams_outstanding']
    assert domain['physical_inventory_sha256']==result['physical_inventory_sha256']
    assert result['status']=='PASS' and result['complete_for_all_length32'] and not result['outstanding_tasks']
    assert result['previous_certificate_sha256']==sha(base/'certificate.json')
    source=a.sector32/'witnesses.json.gz';assert sha(source)==result['witness_sha256']
    new=readgz(source)['protocols'];assert len(new)==result['survivor_rows']
    width_receipt=a.previous_widths/'independent-physical-width.json.gz'
    verified=readgz(width_receipt)
    reference=a.previous_widths/'witnesses.json.gz'
    assert verified['status']=='PASS' and verified['input_sha256']==sha(reference)
    verified_rows=readgz(reference)['protocols'];assert verified['physical_witnesses']==len(verified_rows)
    keys={serialized(r) for r in verified_rows}
    additional=[r for r in new if serialized(r) not in keys]
    subset=None
    if additional:
        with tempfile.TemporaryDirectory(dir=a.destination.parent) as d:
            path=Path(d)/'additional.json.gz'
            path.write_bytes(gzip.compress(json.dumps({'protocols':additional},separators=(',',':')).encode(),mtime=0))
            out=Path(d)/'verified.json.gz'
            subprocess.run([sys.executable,'-B',str(HERE/'audit_witnesses.py'),str(path),str(out),'--workers',str(a.workers)],check=True)
            subset=readgz(out)
            assert subset['status']=='PASS' and subset['physical_witnesses']==len(additional) and subset['input_sha256']==sha(path)
    odd33=D2/'verification/odd_shortening/odd-frontier-dominance.json'
    report33=read(odd33);level=report33['levels']['33']
    assert report33['status']=='PASS' and report33['exact_distance']==2 and level['isolated_rows']==2253
    assert sum(level['earlier_witness_lengths'].values())==level['isolated_rows'] and max(map(int,level['earlier_witness_lengths']))<33
    classes=defaultdict(list)
    for r in [*old,*new]:
        assert r['d_Z']==2 and any(s.count('1')%2 for s in r['generator_matrix_rows'][:r['k']])
        classes[r['output_id']].append(r)
    assert len(classes)==previous['output_classes']+result['new_classes_with_exact_minimum_input_32']
    rows=[]
    for group in classes.values():
        costs=[(r['n'],r['N'],r['w']) for r in group]
        assert len(costs)==len(set(costs))
        for i,x in enumerate(costs):
            assert not any(all(b<=a for b,a in zip(y,x,strict=True)) for j,y in enumerate(costs) if j!=i)
        rows.extend(group)
    rows.sort(key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    a.destination.mkdir()
    table=a.destination/'table.csv'
    columns=('output_id','intrinsic_k','n','N','w','d_Z')
    with table.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=columns,extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)
    audit=dict(status='PASS',complete_within_scope=True,maximum_input_length=33,exact_distance=2,
               scope='All nonzero output tensors with nonzero linear form x -> T(x,x,x), up to CNOT and S.',
               pareto_objectives=['n','N','w'],pareto_triples=len(rows),output_classes=len(classes),
               at_length32=len(new),first_at_length32=result['new_classes_with_exact_minimum_input_32'],
               odd_physical_orbits_at_32=result['physical_orbits'],length33_new_triples=0,
               length32_witnesses_reused=len(new)-len(additional),length32_witnesses_separately_verified=len(additional),
               table_sha256=sha(table),evidence={str(p.resolve().relative_to(D2)):sha(p) for p in
                    (base/'certificate.json',a.sector32/'certificate.json',a.domain,width_receipt,reference,odd33,
                     HERE/'audit_witnesses.py',HERE/'physical_schedule.cpp',Path(__file__))})
    if subset:
        extra=a.destination/'additional-width-checks.json.gz'
        extra.write_bytes(gzip.compress(json.dumps(subset,separators=(',',':')).encode(),mtime=0))
        audit['additional_width_checks_sha256']=sha(extra)
    frontier=a.destination/'frontier.json.gz'
    frontier.write_bytes(gzip.compress(json.dumps(dict(audit,protocols=rows),separators=(',',':')).encode(),mtime=0))
    audit['frontier_sha256']=sha(frontier);(a.destination/'certificate.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(len(rows),len(classes),len(new),len(additional),flush=True)


if __name__=='__main__':
    main()
