"""Bounded, checkpointed exact normalization of hash-bound physical/ID shards."""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

import algebra
import process_control

HERE=Path(__file__).resolve().parent
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def encode(value):return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(path,data):
    if path.exists():
        if path.read_bytes()!=data:raise ValueError('Refusing different immutable evidence: '+str(path))
        return
    temporary=path.with_name(path.name+f'.writing-{os.getpid()}');temporary.write_bytes(data);temporary.replace(path)
def source_hashes():return {name:sha(HERE/name) for name in ('stream_batch.py','algebra.py','process_control.py','normalize.cpp')}

def words(rows):
    bits=[(rows[a]&rows[b]&rows[c]).bit_count()%2 for a,b,c in algebra.terms(len(rows))]
    return [sum(bit<<i for i,bit in enumerate(bits[start:start+64])) for start in range(0,len(bits),64)]
def quotient(rows):
    pairs=[(a,b) for a in range(len(rows)) for b in range(a,len(rows))];pivots={};indices=[]
    for i,row in enumerate(rows):
        v=sum(((row&rows[a]&rows[b]).bit_count()%2)<<j for j,(a,b) in enumerate(pairs))
        while v:
            bit=(v&-v).bit_length()-1
            if bit not in pivots:pivots[bit]=v;indices.append(i);break
            v^=pivots[bit]
    return [rows[i] for i in indices],[1<<i for i in indices]
def prepare(record,kind):
    if kind=='registry':
        q=record['q'];value=record['words'];basis=None
    else:
        raw=record['raw'];rows=raw['logical_rows'];physical,basis=quotient(rows);q=len(physical);value=words(physical)
        assert q==raw['intrinsic_k']>0 and raw['n']==30 and 4<=raw['k']<=12 and raw['r']==2
        H=raw['check_rows'];assert len(H)==algebra.rank(H)==2 and len(rows)==raw['k']
        assert algebra.rank(H+rows)==raw['k']+2 and all(0<=v<1<<30 for v in H+rows)
        syndromes=[sum((h>>j&1)<<i for i,h in enumerate(H)) for j in range(30)]
        assert set(syndromes)=={1,2,3} and raw['d_Z']==2
        assert raw['error_coefficient']==sum(syndromes.count(s)*(syndromes.count(s)-1)//2 for s in (1,2,3))
        assert all(v.bit_count()%2==0 for v in rows) and any((a&b).bit_count()%2 for a in rows for b in rows)
        # Positive common bilinear rank is precisely the nonalternating sector.
        # The pinned input producer/audit separately supplies full projectivity
        # and exact mixed-trilinear checks; this wrapper normalizes outputs only.
    assert 1<=q<=12 and algebra.intrinsic(algebra.tensor(q,value))==q
    return q,value,basis
def replay(record,kind,result):
    q,value,basis=prepare(record,kind);normal=result['normalization'];assert result['index']==record['index'] and normal['q']==q
    assert result['quotient_basis_in_logical_rows']==basis
    if normal['bounded']:assert algebra.image(q,value,normal['basis'])==normal['words']
    else:assert 'words' not in normal and 'basis' not in normal

def stop(process):
    for sig in (signal.SIGTERM,signal.SIGKILL):
        try:os.killpg(process.pid,sig)
        except ProcessLookupError:pass
        try:process.wait(timeout=.3)
        except subprocess.TimeoutExpired:continue
    process.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('part');p.add_argument('output',type=Path)
    p.add_argument('--worker',type=Path,required=True);p.add_argument('--workers',type=int,default=2);p.add_argument('--chunk',type=int,default=256)
    p.add_argument('--seconds',type=float,default=900,help='Whole-part monotonic deadline, including checkpoint replay')
    p.add_argument('--native-seconds',type=float,default=180,help='Additional upper bound for each native batch')
    p.add_argument('--expected-manifest-sha256',required=True)
    a=p.parse_args();assert __debug__ and 1<=a.workers<=32 and 1<=a.chunk<=512 and a.seconds>0 and a.native_seconds>0
    begun=time.monotonic();deadline=begun+a.seconds
    def remaining():
        seconds=deadline-time.monotonic()
        if seconds<=0:raise TimeoutError('Whole-part normalization deadline exhausted')
        return seconds
    process_control.install_handlers();assert sha(a.input/'manifest.json')==a.expected_manifest_sha256
    manifest=read(a.input/'manifest.json');part=manifest['parts'][a.part];inputfile=a.input/part['file']
    assert sha(inputfile)==part['sha256']
    buildfile=a.worker.with_suffix('.build.json');build=read(buildfile)
    assert sha(a.worker)==build['binary_sha256']
    compiled=build.get('code_sha256',build.get('inputs',{}).get('source_sha256'))
    assert compiled==sha(HERE/'normalize.cpp')==manifest['normalizer_source_sha256']
    identity=dict(schema='d2-rank2-union-normalization-input-v1',manifest_sha256=sha(a.input/'manifest.json'),part=a.part,
        input_sha256=sha(inputfile),kind=part['kind'],records=part['records'],worker_sha256=sha(a.worker),build_sha256=sha(buildfile),
        source_sha256=source_hashes(),chunk=a.chunk)
    a.output.mkdir(parents=True,exist_ok=True)
    lock=(a.output/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    publish(a.output/'inputs.json',encode(identity));chunks=a.output/'chunks';chunks.mkdir(exist_ok=True)
    kind=part['kind']
    def compute(start,records):
        remaining()
        path=chunks/f'{start:09d}.jsonl';receiptpath=path.with_suffix('.receipt.json')
        local=dict(identity_sha256=sha(a.output/'inputs.json'),start=start,count=len(records),records_sha256=hashlib.sha256(b''.join(encode(r) for r in records)).hexdigest())
        if receiptpath.exists():
            receipt=read(receiptpath);assert receipt['inputs']==local and sha(path)==receipt['data_sha256']
            values=[json.loads(line) for line in path.open()];assert len(values)==len(records)
            for row,value in zip(records,values,strict=True):replay(row,kind,value)
        else:
            prepared=[prepare(row,kind) for row in records]
            payload=''.join(' '.join(map(str,[q,*word]))+'\n' for q,word,_ in prepared)
            limit=min(a.native_seconds,remaining())
            process=process_control.start([str(a.worker.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
            try:
                stdout,stderr=process.communicate(payload,timeout=limit)
                if process.returncode:raise RuntimeError('Normalizer failed: '+stderr)
            finally:
                stop(process);process_control.finished(process)
            normals=[json.loads(line) for line in stdout.splitlines()];assert len(normals)==len(records)
            values=[dict(index=row['index'],quotient_basis_in_logical_rows=basis,normalization=normal)
                for row,(_,_,basis),normal in zip(records,prepared,normals,strict=True)]
            for row,value in zip(records,values,strict=True):replay(row,kind,value)
            publish(path,b''.join(encode(v) for v in values))
            publish(receiptpath,encode(dict(inputs=local,data_sha256=sha(path))))
        remaining()
        return dict(start=start,count=len(records),file=str(path.relative_to(a.output)),data_sha256=sha(path),receipt_sha256=sha(receiptpath),
            bounded=sum(v['normalization']['bounded'] for v in values),unbounded_indices=[v['index'] for v in values if not v['normalization']['bounded']])
    def batches():
        block=[];start=0;previous=-1
        for line in inputfile.open():
            row=json.loads(line);assert row['index']>previous;previous=row['index'];block.append(row)
            if len(block)==a.chunk:yield start,block;start+=len(block);block=[]
        if block:yield start,block;start+=len(block)
        assert start==part['records']
    completed=[]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        iterator=iter(batches());pending=deque()
        for _ in range(2*a.workers):
            item=next(iterator,None)
            if item is None:break
            remaining();pending.append(pool.submit(compute,*item))
        while pending:
            result=pending.popleft().result();completed.append(result)
            print(json.dumps(dict(event='chunk_complete',part=a.part,start=result['start'],count=result['count'],bounded=result['bounded'])),flush=True)
            item=next(iterator,None)
            if item is not None:remaining();pending.append(pool.submit(compute,*item))
    assert sum(v['count'] for v in completed)==part['records']
    target=a.output/'answers.jsonl';temporary=target.with_name('answers.writing-'+str(os.getpid()))
    with temporary.open('wb') as out:
        for item in completed:
            path=a.output/item['file'];assert sha(path)==item['data_sha256']
            with path.open('rb') as stream:
                while data:=stream.read(1024*1024):out.write(data)
    if target.exists():assert sha(target)==sha(temporary);temporary.unlink()
    else:temporary.replace(target)
    result=dict(schema='d2-rank2-union-normalization-part-v1',complete=True,identity=identity,records=part['records'],
        bounded=sum(v['bounded'] for v in completed),unbounded_indices=[i for v in completed for i in v['unbounded_indices']],
        output_sha256=sha(target),chunks=completed)
    remaining();publish(a.output/'receipt.json',encode(result))
    operational=a.output/f'run-{time.time_ns()}.json';publish(operational,encode(dict(elapsed_seconds=time.monotonic()-begun,workers=a.workers,receipt_sha256=sha(a.output/'receipt.json'))))
    print(json.dumps(dict(complete=True,part=a.part,records=part['records'],bounded=result['bounded'],seconds=time.monotonic()-begun)),flush=True)

if __name__=='__main__':main()
