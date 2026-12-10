"""Test the published Pareto envelope directly against every raw physical candidate."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification'))
from audit_cutoff import verify_matrix
from audit_through25 import pareto,semantic
sys.path.insert(0,str(D2/'baseline/indexed_domain'))
from domain import sha


def read(path):return json.loads(path.read_bytes())


def independently_project(raw,basis):
    rows=[0]*len(basis)
    for i,mask in enumerate(basis):
        assert 0<mask<1<<len(raw['logical_rows'])
        for b,label in enumerate(raw['logical_rows']):
            if mask>>b&1:rows[i]^=label
    bits=[]
    for c,w in enumerate(rows):
        bits.append(w.bit_count()%2)
        bits.extend((v&w).bit_count()%2 for v in rows[:c])
        bits.extend((rows[a]&rows[b]&w).bit_count()%2 for a in range(c) for b in range(a+1,c))
    piv={}
    for x in rows:
        value=sum(((x&a&b).bit_count()%2)<<i for i,(a,b) in enumerate(
            ( (a,b) for j,a in enumerate(rows) for b in rows[j:] )))
        while value:
            p=value.bit_length()-1
            if p not in piv:piv[p]=value;break
            value^=piv[p]
    assert len(piv)==len(basis)==raw['intrinsic_k']
    words=[sum(b<<j for j,b in enumerate(bits[i:i+64])) for i in range(0,len(bits),64)]
    return str(len(rows))+'_'+''.join(f'{w:016x}' for w in words)


def audit_batch(args):
    exe,tests=args
    payload=''.join(f'@ {k} {threshold}\n'+'\n'.join(rows)+'\n' for _,_,k,threshold,rows in tests)
    run=subprocess.run([str(exe),'--batch','--max-states','16777216','--max-hyperplanes','18446744073709551615'],
                       input=payload,capture_output=True,text=True,check=True,timeout=300)
    results=[]
    for test,line in zip(tests,run.stdout.splitlines(),strict=True):
        idx,i,k,t,_=test;res=json.loads(line)
        assert res['status']=='NO' and res['threshold']==t and res['k']==k,(idx,i,res)
        results.append((idx,i,t,res['trace64'],res['visited_states'],res['hyperplanes_examined']))
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=4);args=p.parse_args()
    assert __debug__ and args.workers>0 and not args.output.exists()
    rawpath=HERE/'n33-raw-complete.json';inv=read(rawpath)
    member=D2/'results/bridge33-members';m=read(member/'publication.json')
    ip=D2/'results/bridge33-output-map.json';ids=read(ip)
    fp=D2/'results/frontier33-projective/frontier.json';front=read(fp)
    assert inv['complete_raw_length'] and inv['n']==33 and m['inventory_sha256']==sha(rawpath)==ids['inventory_sha256']
    assert ids['members_sha256']==sha(member/'publication.json') and front['common']['output_map_sha256']==sha(ip)
    assert front['candidate_orbits']==inv['candidate_orbits']==221359 and front['isolated_length']==33 and front['complete']
    by_class=defaultdict(list);witnesses={}
    for row in front['protocols']:
        verify_matrix(row);by_class[row['output_id']].append((row['N'],row['w']))
        location=row['source_task'],row['source_ordinal'];assert location not in witnesses;witnesses[location]=row
    assert pareto(front['protocols'])=={semantic(row) for row in front['protocols']}
    assert len(by_class)==ids['outputs']==front['output_classes']
    subset=D2/'results/wide33-resolved/resolved-25d108953351f600.json';direct=read(subset)
    assert direct['domain_sha256']==read(D2/'data/tasks33-indexed/index.json')['scientific_domain_sha256']
    tests=[];bounded=old_checked=0;found=set()
    for s,(filename,digest,count) in inv['tasks'].items():
        idx=int(s)
        if not count:continue
        f=D2/filename;assert sha(f)==digest
        values=[json.loads(line) for line in f.open()];assert values.pop()['nonzero_representatives']==len(values)==count
        pf=member/f'task-{idx:08}.json.gz';assert sha(pf)==m['receipts'][s]
        doc=json.loads(gzip.decompress(pf.read_bytes()));assert doc['identity']['raw_sha256']==digest
        original=[]
        if s in direct['receipts']:
            old=subset.parent/f'projective-task-{idx:06}.json'
            assert sha(old)==direct['receipts'][s][0];original=read(old)['candidates']
            assert len(original)==count
        for i,(raw,(tag,basis)) in enumerate(zip(values,doc['members'],strict=True)):
            assert tag==independently_project(raw,basis)
            oid=ids['groups'][tag]['output_id'];k=raw['k'];N=k+raw['r']
            limit=min(w for footprint,w in by_class[oid] if footprint<=N)
            if original:
                old=original[i]
                assert old['output_id']==oid and old['w']>=limit and old['N']==N
                assert all(old[f]==raw[f] for f in ('n','k','r','logical_rows','check_rows','orbit_size'))
                old_checked+=1
            if (idx,i) in witnesses:
                row=witnesses[idx,i];assert row['output_id']==oid and row['w']==limit
                assert all(row[f]==raw[f] for f in ('n','r','k','intrinsic_k','orbit_size','check_rows','logical_rows'))
                found.add((idx,i))
            if k+1>=limit:
                bounded+=1
            else:
                strings=[format(x,'033b')[::-1] for x in raw['logical_rows']+raw['check_rows']]
                tests.append((idx,i,k,limit-1,strings))
    assert found==witnesses.keys() and old_checked==direct['resolved_candidates'] and len(tests)+bounded==inv['candidate_orbits']
    wd=D2.parent/'research/width';sources={n:sha(wd/n) for n in ('reverse.cpp','width.hpp','reverse.hpp')}
    build=HERE/'physical-build';build.mkdir(exist_ok=True);exe=build/('reverse-'+hashlib.sha256(str(sources).encode()).hexdigest()[:16])
    if not exe.exists():subprocess.run(['c++','-std=c++17','-O3',str(wd/'reverse.cpp'),'-o',str(exe)],check=True)
    batches=[(exe,tests[i:i+64]) for i in range(0,len(tests),64)]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:answers=[r for ret in pool.map(audit_batch,batches) for r in ret]
    proof=dict(schema='d2-isolated-frontier-all-physical-envelope-audit-v1',status='PASS',n=33,
               logical_tasks=inv['all_retained']+inv['excluded'],excluded_tasks=inv['excluded'],
               fully_enumerated_tasks=inv['all_retained'],physical_orbits=inv['candidate_orbits'],
               outputs=len(by_class),pareto_triples=len(witnesses),physical_optimality_from_final_cut=bounded,
               physical_negative_thresholds=len(answers),cohort_individually_resolved_agreements=old_checked,
               frontier_sha256=sha(fp),raw_census_sha256=sha(rawpath),output_map_sha256=sha(ip),
               members_sha256=sha(member/'publication.json'),direct_subset_sha256=sha(subset),
               auditor_sha256=sha(Path(__file__)),standalone_width_sha256=sha(exe),width_sources=sources,
               decisions=answers)
    args.output.write_text(json.dumps(proof,separators=(',',':'))+'\n')
    print(len(by_class),len(witnesses),bounded,len(answers),old_checked,flush=True)


if __name__=='__main__':main()
