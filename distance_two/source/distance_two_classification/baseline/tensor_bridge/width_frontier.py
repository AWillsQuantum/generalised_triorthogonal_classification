"""Compute an isolated length frontier, with exact threshold decisions for every possible improvement."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from bridge import D2,HERE,check_basis,read,sha
sys.path.insert(0,str(D2/'verification'))
from audit_cutoff import verify_matrix
from audit_through25 import pareto,semantic
sys.path.insert(0,str(D2.parent/'research/verification'))
from width import schedule


def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()


def solve(item):
    oid,entries,ids,common,exe,out,verify=item
    entries.sort(key=lambda e:(e[3]['k']+e[3]['r'],e[3]['k'],e[0],e[1]))
    lines=[]
    for idx,i,tag,raw in entries:
        lines.append(' '.join(map(str,[idx,i,raw['n'],raw['k'],raw['r'],*raw['logical_rows'],*raw['check_rows']]))+'\n')
    data=''.join(lines).encode()
    f=out/(hashlib.sha256(oid.encode()).hexdigest()+'.json.gz')
    identity=dict(common,output_id=oid,corpus_sha256=hashlib.sha256(data).hexdigest(),orbits=len(entries))
    if f.exists() and not verify:
        prev=json.loads(gzip.decompress(f.read_bytes()));assert prev['identity']==identity
        return sha(f),prev['witnesses'],len(prev['events'])
    run=subprocess.run([str(exe)],input=data,capture_output=True,check=True,timeout=900)
    events=[json.loads(line) for line in run.stdout.splitlines()]
    assert events.pop()==['complete',len(entries)]
    pos=0;best=None;trials=[]
    for idx,i,tag,raw in entries:
        k,n=raw['k'],raw['n'];N=k+raw['r'];lower=k+1
        if best is not None and best<=lower:continue
        e=events[pos];pos+=1
        assert e[1:3]==[idx,i]
        if e[0]=='no':
            assert best is not None and e[3]==best-1 and best-1<=N
            continue
        w=e[3]
        assert e[0]=='yes' and lower<=w<=N and (best is None or w<best)
        matrix=[format(x,f'0{n}b')[::-1] for x in raw['logical_rows']+raw['check_rows']]
        sched=schedule(matrix,k,e[4]);assert sched['width']==w
        canonical={a:ids[tag][a] for a in ('output_id','intrinsic_k','canonicalization','output_words')}
        row=dict(raw,kind='candidate',N=N,w=w,schedule=sched,generator_matrix_rows=matrix,
                 source_task=idx,source_ordinal=i,**canonical)
        verify_matrix(row)
        best=w;trials.append(row)
    assert pos==len(events) and trials
    survivors=pareto(trials)
    rows=[r for r in trials if semantic(r) in survivors]
    assert len(rows)==len(survivors)
    val=dict(identity=identity,events=events,witnesses=rows)
    blob=gzip.compress(encode(val),mtime=0)
    if verify:assert f.read_bytes()==blob
    else:
        temp=f.with_name(f.name+f'.tmp-{os.getpid()}');temp.write_bytes(blob);temp.replace(f)
    return sha(f),rows,len(events)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('inventory','members','output_map','output'):p.add_argument(name,type=Path)
    p.add_argument('--workers',type=int,default=4);p.add_argument('--verify-only',action='store_true')
    args=p.parse_args();assert __debug__ and args.workers>0
    out=args.output.resolve();out.mkdir(exist_ok=True,parents=True)
    inv=read(args.inventory);pub=read(args.members/'publication.json');ids=read(args.output_map)
    assert inv['complete_raw_length'] and inv['status']==ids['status']=='PASS'
    assert ids['inventory_sha256']==sha(args.inventory)==pub['inventory_sha256']
    assert ids['members_sha256']==sha(args.members/'publication.json') and inv['candidate_orbits']==ids['physical_orbits']
    assert set(pub['receipts'])==set(inv['tasks']) and ids['groups'].keys()==pub['keys'].keys()
    grouped=defaultdict(list)
    for idx,(filename,digest,count) in inv['tasks'].items():
        if not count:
            assert pub['receipts'][idx] is None;continue
        src=D2/filename;assert sha(src)==digest
        old=args.members/f'task-{int(idx):08}.json.gz';assert sha(old)==pub['receipts'][idx]
        part=json.loads(gzip.decompress(old.read_bytes()))
        assert part['identity']['raw_sha256']==digest and part['identity']['task_index']==int(idx)
        values=[json.loads(line) for line in src.open()]
        assert values.pop()['nonzero_representatives']==len(values)==count
        for i,(raw,(tag,basis)) in enumerate(zip(values,part['members'],strict=True)):
            check_basis(raw,tag,basis)
            oid=ids['groups'][tag]['output_id'];grouped[oid].append((int(idx),i,tag,raw))
    assert len(grouped)==ids['outputs'] and sum(map(len,grouped.values()))==inv['candidate_orbits']
    build=out/'build';build.mkdir(exist_ok=True)
    header=D2.parent/'research/width'
    sources={str(f.relative_to(D2.parent)):sha(f) for f in (HERE/'pareto_width.cpp',header/'width.hpp',header/'reverse.hpp')}
    exe=build/('pareto-width-'+hashlib.sha256(encode(sources)).hexdigest()[:16])
    cmd=['c++','-O3','-std=c++20','-I'+str(header),str(HERE/'pareto_width.cpp'),'-o',str(exe)]
    if not exe.exists():subprocess.run(cmd,check=True)
    common=dict(domain_sha256=sha(args.inventory),output_map_sha256=sha(args.output_map),members_sha256=ids['members_sha256'],
                worker_sha256=sha(exe),driver_sha256=sha(Path(__file__)),native_sources=sources,
                python_width_sha256=sha(D2.parent/'research/verification/width.py'))
    names=sorted(grouped,key=lambda oid:(-len(grouped[oid]),oid))
    items=((oid,grouped[oid],ids['groups'],common,exe,out,args.verify_only) for oid in names)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:records=list(pool.map(solve,items))
    protocols=sorted((row for _,witnesses,_ in records for row in witnesses),
                     key=lambda row:(row['intrinsic_k'],row['output_id'],row['n'],row['N'],row['w']))
    assert pareto(protocols)=={semantic(r) for r in protocols}
    summary=dict(schema='d2-projective-isolated-pareto-v1',exact_distance=2,isolated_length=inv['n'],complete=True,
                 retained_tasks=inv['all_retained'],excluded_tasks=inv['excluded'],candidate_orbits=inv['candidate_orbits'],
                 output_classes=len(grouped),pareto_triples=len(protocols),matrices_requiring_threshold_search=sum(r[2] for r in records),
                 common=common,class_receipts={oid:r[0] for oid,r in zip(names,records)},protocols=protocols)
    target=out/'frontier.json'
    if target.exists():assert target.read_bytes()==encode(summary)
    else:target.write_bytes(encode(summary))
    print(len(grouped),len(protocols),summary['matrices_requiring_threshold_search'],flush=True)


if __name__=='__main__':main()
