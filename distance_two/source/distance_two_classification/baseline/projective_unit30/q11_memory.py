"""Finite stratified native cost sample; never certifies complete child coverage."""
import argparse
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
from math import factorial
from pathlib import Path
import subprocess
import time


def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def packed(value):return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['prepare','run'])
    p.add_argument('--parent',type=Path);p.add_argument('--proof-sha256');p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--plan-sha256');p.add_argument('--producer',type=Path,required=True);p.add_argument('--range-package',type=Path,required=True)
    p.add_argument('--worker',type=Path);p.add_argument('--output',type=Path);p.add_argument('--workers',type=int,default=8)
    p.add_argument('--seconds',type=int,default=1200);p.add_argument('--samples',type=int,default=16);p.add_argument('--chunk',type=int,default=8)
    a=p.parse_args()
    if min(a.workers,a.seconds,a.samples,a.chunk)<=0 or a.workers>8 or a.samples*a.chunk>2048:raise ValueError('Finite pilot bounds exceeded')
    common_path=a.range_package/'common.py'
    manifest=a.range_package/'production-source-manifest.json'
    if not manifest.exists():manifest=a.range_package.resolve().parents[2]/'manifest.json'
    if sha(manifest)!='9ff980ec315f544bbc894edf534d359486fd4d3809f16d7e57caa8c8ff098c20':raise ValueError('Wrong range release')
    root=a.range_package.resolve().parents[2]
    for name,digest in json.loads(manifest.read_bytes())['sources'].items():
        if sha(root/name)!=digest:raise ValueError('Changed range release source')
    spec=importlib.util.spec_from_file_location('frozen_range_common',common_path);common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
    producer_pin='6dd9531222dd5d1c2428bbe5bc3d3488a2d462495c49825badc8ca65d822b388'
    old=common.load_producer(a.producer,producer_pin);old.process_control.install_handlers()
    if a.phase=='prepare':
        if not a.parent or not a.proof_sha256 or a.plan.exists():raise ValueError('Supply fresh plan and pinned parent')
        proof_path=a.parent.with_suffix('.proof.json')
        if sha(proof_path)!=a.proof_sha256:raise ValueError('Wrong parent proof')
        proof=json.loads(proof_path.read_bytes())
        if proof['schema']!='d2-projective-descent-complete-v1' or(proof['n'],proof['k'])!=(30,12):raise ValueError('Wrong parent scope')
        count=proof['projective_orbits'];starts=sorted({(i*((count-a.chunk)//a.chunk)//max(1,a.samples-1))*a.chunk for i in range(a.samples)})
        if count<a.chunk or any(b<a0+a.chunk for a0,b in zip(starts,starts[1:])):raise ValueError('Overlapping sample')
        wanted={index:start for start in starts for index in range(start,start+a.chunk)}
        selected={start:[]for start in starts};digest=hashlib.sha256();mass=0;previous=None;hist=Counter();actual=0
        with a.parent.open('rb')as source:
            for i,line in enumerate(source):
                digest.update(line);row=json.loads(line);key=tuple(row['key']);aut=row['automorphism_order'];weight=row['orbit_size']
                if row['kind']!='projective_orbit' or(previous is not None and key<=previous)or aut<=0 or aut*weight!=factorial(30):raise ValueError('Malformed parent ledger')
                previous=key;mass+=weight;hist[aut]+=1;actual+=1
                if i in wanted:selected[wanted[i]].append(row)
        if digest.hexdigest()!=proof['ledger_sha256']or actual!=count or mass!=proof['projective_mass']:raise ValueError('Parent identity/count/mass fails')
        samples=[]
        for start,rows in sorted(selected.items()):
            if len(rows)!=a.chunk:raise ValueError('Truncated sample')
            payload=''.join(' '.join(map(str,r['logical_rows']))+'\n'for r in rows).encode()
            forms=[old.admissible(r['logical_rows'],30)for r in rows]
            samples.append(dict(start=start,count=len(rows),rows=rows,payload_sha256=hashlib.sha256(payload).hexdigest(),mass=sum(r['orbit_size']for r in rows),admissible_functionals=sum(forms),weighted_incidence=sum(r['orbit_size']*f for r,f in zip(rows,forms))))
        result=dict(schema='d2-projective-stratified-pilot-v1',coverage='selected_parent_ranges_only',n=30,k=11,parent_count=count,parent_mass=mass,
                    source=dict(ledger_sha256=digest.hexdigest(),proof_sha256=a.proof_sha256,parent_file=a.parent.name,source_k=12,source_projective_only=True),
                    parent_automorphism_order_histogram=dict(sorted(hist.items())),samples=samples,source_sha256=sha(Path(__file__).resolve()))
        old.publish(a.plan,packed(result));print(json.dumps(dict(plan=str(a.plan),sha256=sha(a.plan),samples=len(samples),parents=len(wanted))),flush=True);return
    if not a.worker or not a.output or sha(a.plan)!=a.plan_sha256:raise ValueError('Supply pinned plan and worker/output')
    plan=json.loads(a.plan.read_bytes())
    if plan['schema']!='d2-projective-stratified-pilot-v1'or plan['source_sha256']!=sha(Path(__file__).resolve()):raise ValueError('Plan/source scope differs')
    domain=common.native_identity(old,a.worker,30,11,plan['source']);a.output.mkdir(parents=True,exist_ok=True)
    parts=a.output/'q11-parts';parts.mkdir(exist_ok=True);deadline=time.monotonic()+a.seconds
    def execute(entry):
        payload=''.join(' '.join(map(str,row['logical_rows']))+'\n'for row in entry['rows']).encode()
        if hashlib.sha256(payload).hexdigest()!=entry['payload_sha256']:raise ValueError('Changed sample payload')
        target=parts/f"{entry['start']:09d}-{entry['count']:05d}.jsonl";rp=target.with_suffix('.receipt.json')
        inputs=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256']);started=time.monotonic()
        if rp.exists():
            receipt=json.loads(rp.read_bytes())
            if receipt['inputs']!=inputs or receipt['output_sha256']!=sha(target):raise ValueError('Changed native checkpoint')
            body=target.read_bytes()
        else:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('Pilot deadline')
            process=old.process_control.start(['/usr/bin/time','-v','-o',str(target.with_suffix('.resource.txt')),str(a.worker.resolve()),'down','30','12',str((1<<30)-1)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
            try:
                body,error=process.communicate(payload,timeout=remaining)
                if process.returncode:raise RuntimeError(error.decode(errors='replace'))
            finally:old.stop(process);old.process_control.finished(process)
        footer=json.loads(body.rstrip(b'\n').rsplit(b'\n',1)[-1])
        expected=dict(kind='projective_complete',input_orbits=entry['count'],input_projective_orbits=entry['count'],input_projective_mass=entry['mass'],support_order=factorial(30),distinct_projective_orbits=body.count(b'\n')-1,admissible_functionals=entry['admissible_functionals'],weighted_incidence=entry['weighted_incidence'])
        if any(footer.get(key)!=value for key,value in expected.items()):raise ValueError('Independent sample incidence/footer fails')
        if not rp.exists():old.publish(target,body);old.publish(rp,packed(dict(inputs=inputs,output_sha256=sha(target))))
        import zstandard
        compressed=zstandard.ZstdCompressor(level=3).compress(body);cp=target.with_suffix('.jsonl.zst')
        if cp.exists():
            if cp.read_bytes()!=compressed:raise ValueError('Changed compressed sample')
        else:old.publish(cp,compressed)
        result=dict(start=entry['start'],count=entry['count'],wall_seconds=time.monotonic()-started,raw_bytes=len(body),zstd_bytes=len(compressed),footer=footer,output_sha256=sha(target),receipt_sha256=sha(rp),compressed_sha256=sha(cp),resource_sha256=sha(target.with_suffix('.resource.txt')))
        print(json.dumps(dict(kind='pilot_range_complete',**result)),flush=True);return result
    results=[]
    with ThreadPoolExecutor(max_workers=a.workers)as pool:
        iterator=iter(plan['samples']);pending=deque()
        for _ in range(2*a.workers):
            entry=next(iterator,None)
            if entry is None:break
            pending.append(pool.submit(execute,entry))
        while pending:
            results.append(pending.popleft().result());entry=next(iterator,None)
            if entry is not None:pending.append(pool.submit(execute,entry))
    report=dict(schema='d2-projective-stratified-pilot-result-v1',coverage='selected_parent_ranges_only',plan_sha256=sha(a.plan),source_sha256=sha(Path(__file__).resolve()),domain=domain,ranges=results)
    path=a.output/f'pilot-result-{time.time_ns()}.json';old.publish(path,packed(report));print(json.dumps(dict(report=str(path),parents=sum(x['count']for x in results))),flush=True)


if __name__=='__main__':main()
