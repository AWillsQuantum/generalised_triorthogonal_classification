"""Bounded native chunks and disk-backed exact projective descent continuation.

Native chunk contracts are those of a pinned frozen producer. The continuation
is separately bound in the final proof; existing chunk identities never change.
"""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import importlib.util
import json
from math import factorial
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def ordered(pool, function, values, window):
    iterator=iter(values);pending=deque()
    for _ in range(window):
        value=next(iterator,None)
        if value is None:break
        pending.append(pool.submit(function,value))
    while pending:
        yield pending.popleft().result()
        value=next(iterator,None)
        if value is not None:pending.append(pool.submit(function,value))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['native','merge','all']);p.add_argument('n',type=int);p.add_argument('k',type=int);p.add_argument('directory',type=Path)
    p.add_argument('--producer',type=Path,required=True);p.add_argument('--producer-manifest-sha256',required=True)
    p.add_argument('--parent',type=Path,required=True);p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--validator',type=Path);p.add_argument('--chunk',type=int,default=8);p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seconds',type=int,default=3600);p.add_argument('--validation-batch',type=int,default=8192)
    a=p.parse_args();n,k=a.n,a.k
    if n%2 or not 4<=n<=32 or not 1<=k<n//2-1 or min(a.chunk,a.workers,a.seconds,a.validation_batch)<1:
        raise ValueError('Unsupported downward domain/resource limit')
    producer=a.producer.resolve();manifest=producer/'production-source-manifest.json'
    if sha(manifest)!=a.producer_manifest_sha256:raise ValueError('Wrong frozen producer')
    source_root=producer.parents[2]
    for name,expected in json.loads(manifest.read_bytes())['sources'].items():
        if sha(source_root/name)!=expected:raise ValueError('Changed producer source '+name)
    spec=importlib.util.spec_from_file_location('frozen_projective_level',producer/'level.py');old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    old.process_control.install_handlers()
    rows,source=old.load_source(a.parent,n,k,False)
    directory=a.directory;directory.mkdir(parents=True,exist_ok=True);parts=directory/f'q{k:02}-parts';parts.mkdir(exist_ok=True)
    lock=(directory/f'q{k:02}.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    build_path=a.worker.with_suffix('.build.json');build=json.loads(build_path.read_bytes());worker_hash=sha(a.worker)
    if build['schema']!='d2-projective-descent-build-v1' or build['binary_sha256']!=worker_hash:raise ValueError('Wrong native worker')
    for name,expected in build['inputs']['sources'].items():
        if sha(source_root/name)!=expected:raise ValueError('Changed native worker dependency '+name)
    domain=dict(n=n,k=k,check_rows=[(1<<n)-1],mode='down',source=source,worker_sha256=worker_hash,
                build_sha256=sha(build_path),sources=old.source_hashes())
    continuation=dict(schema='d2-projective-disk-continuation-v1',producer_manifest_sha256=a.producer_manifest_sha256,
        sources={str(path.relative_to(ROOT)):sha(path)for path in[Path(__file__).resolve(),HERE/'physical.cpp',HERE/'build.py']},
        representative_rule='first occurrence in ascending immutable parent ranges and native child order',
        key_order='concatenated unsigned uint64 big-endian words')
    deadline=time.monotonic()+a.seconds;order=factorial(n)
    divisor=(1<<(n-2-2*k))-1;incidence=sum(row['orbit_size']*old.admissible(row['logical_rows'],n)for row in rows)
    if divisor<=0 or incidence%divisor:raise ValueError('Nonintegral projective incidence')
    expected_mass=incidence//divisor

    def paths(start):
        count=min(a.chunk,len(rows)-start);dest=parts/f'{start:09d}-{count:05d}.jsonl'
        return dest,dest.with_suffix('.receipt.json')

    def execute(start):
        batch=rows[start:start+a.chunk];payload=''.join(' '.join(map(str,row['logical_rows']))+'\n'for row in batch).encode()
        dest,receipt_path=paths(start);inputs=dict(domain=domain,start=start,count=len(batch),payload_sha256=hashlib.sha256(payload).hexdigest())
        if receipt_path.exists():
            receipt=json.loads(receipt_path.read_bytes())
            if receipt['inputs']!=inputs or receipt['output_sha256']!=sha(dest):raise ValueError('Changed native chunk')
            with dest.open('rb') as stream:
                footer=None;lines=0
                for line in stream:footer=line;lines+=1
            footer=json.loads(footer)
        else:
            if a.phase=='merge':raise ValueError('Missing completed native range '+str(start))
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('Finite native budget exhausted; completed chunks retained')
            process=old.process_control.start([str(a.worker.resolve()),'down',str(n),str(k+1),str((1<<n)-1)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
            try:
                try:data,error=process.communicate(payload,timeout=remaining)
                except subprocess.TimeoutExpired:old.stop(process);raise
                if process.returncode:raise RuntimeError(error.decode(errors='replace'))
            finally:old.stop(process);old.process_control.finished(process)
            footer=json.loads(data.rstrip(b'\n').rsplit(b'\n',1)[-1]);lines=data.count(b'\n')
        if(footer['kind']!='projective_complete'or footer['input_orbits']!=len(batch)
           or footer['input_projective_orbits']!=len(batch)or footer['input_projective_mass']!=sum(x['orbit_size']for x in batch)
           or footer['support_order']!=order or footer['distinct_projective_orbits']!=lines-1
           or footer['admissible_functionals']!=sum(old.admissible(x['logical_rows'],n)for x in batch)
           or footer['weighted_incidence']!=sum(x['orbit_size']*old.admissible(x['logical_rows'],n)for x in batch)):
            raise ValueError('Native footer differs from independently counted parent incidence')
        if not receipt_path.exists():
            old.publish(dest,data);old.publish(receipt_path,old.packed(dict(inputs=inputs,output_sha256=sha(dest))))
        return start,dest,receipt_path

    starts=range(0,len(rows),a.chunk)
    if a.phase in ('native','all'):
        with ThreadPoolExecutor(max_workers=a.workers)as pool:
            for count,_ in enumerate(ordered(pool,execute,starts,2*a.workers),1):
                if count%100==0:print(json.dumps(dict(kind='native_progress',completed_ranges=count,total_ranges=len(starts))),flush=True)
        old.publish(directory/f'q{k:02}-native-continuation.json',old.packed(dict(continuation=continuation,domain=domain,complete_ranges=len(starts))))
        if a.phase=='native':return
    if a.validator is None:raise ValueError('Merge requires the standalone physical validator')
    validator_build=a.validator.with_suffix('.build.json');vb=json.loads(validator_build.read_bytes())
    if vb['schema']!='d2-projective-physical-build-v1'or vb['binary_sha256']!=sha(a.validator):raise ValueError('Wrong physical validator')
    if vb['inputs']['sources']!={name:sha(HERE/name)for name in('physical.cpp','build.py')}:raise ValueError('Changed physical validator source')
    continuation.update(validator_sha256=sha(a.validator),validator_build_sha256=sha(validator_build))
    database=directory/f'q{k:02}-dedup.sqlite';db=sqlite3.connect(database)
    db.execute('PRAGMA journal_mode=DELETE');db.execute('PRAGMA synchronous=FULL');db.execute('PRAGMA cache_size=-65536')
    db.executescript('CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);'
                    'CREATE TABLE IF NOT EXISTS orbits(key BLOB PRIMARY KEY,body BLOB NOT NULL,weight TEXT NOT NULL,aut TEXT NOT NULL,origin_start INTEGER NOT NULL,origin_ordinal INTEGER NOT NULL);'
                    'CREATE TABLE IF NOT EXISTS parts(start INTEGER PRIMARY KEY,receipt TEXT NOT NULL,output TEXT NOT NULL);'
                    'CREATE TRIGGER IF NOT EXISTS reject_conflicting_weight BEFORE UPDATE ON orbits BEGIN SELECT RAISE(ABORT,"Conflicting exact orbit weight"); END;')
    identity=old.packed(dict(domain=domain,continuation=continuation)).decode();prior=db.execute('SELECT value FROM metadata WHERE key="identity"').fetchone()
    if prior is not None and prior[0]!=identity:raise ValueError('SQLite checkpoint belongs to another continuation')
    if prior is None:db.execute('INSERT INTO metadata VALUES("identity",?)',(identity,));db.commit()
    done={start:(receipt,out)for start,receipt,out in db.execute('SELECT start,receipt,output FROM parts ORDER BY start')}
    if list(done)!=list(starts)[:len(done)]:raise ValueError('Checkpoint does not contain a consecutive range prefix')
    old_rows=db.execute('SELECT COUNT(*) FROM orbits').fetchone()[0];verified_old_rows=0
    inventory=[]
    for start in starts:
        if time.monotonic()>=deadline:raise TimeoutError('Finite merge budget exhausted; committed ranges retained')
        _,dest,receipt_path=execute(start);rh,oh=sha(receipt_path),sha(dest)
        inventory.append(dict(output=str(dest.relative_to(directory)),receipt=str(receipt_path.relative_to(directory)),output_sha256=oh,receipt_sha256=rh))
        if start in done:
            if done[start]!=(rh,oh):raise ValueError('Previously ingested range changed')
            # A checkpoint is derived state, not evidence. Independently replay
            # every committed range against it before trusting resumed bodies.
            # The stored earliest origin must be no later than every observed
            # occurrence; exactly one real occurrence must match each row.
            with dest.open('rb')as stream:
                for ordinal,line in enumerate(stream):
                    row=json.loads(line)
                    if row['kind']=='projective_complete':break
                    key=struct.pack('>'+str(len(row['key']))+'Q',*row['key'])
                    saved=db.execute('SELECT body,weight,aut,origin_start,origin_ordinal FROM orbits WHERE key=?',(key,)).fetchone()
                    if saved is None or (saved[3],saved[4])>(start,ordinal):raise ValueError('Checkpoint omitted or changed the earliest occurrence')
                    if saved[1:3]!=(str(row['orbit_size']),str(row['automorphism_order'])):raise ValueError('Checkpoint orbit weight changed')
                    if (saved[3],saved[4])==(start,ordinal):
                        if saved[0]!=line:raise ValueError('Checkpoint physical representative changed')
                        verified_old_rows+=1
            if len(inventory)==len(done) and verified_old_rows!=old_rows:raise ValueError('Checkpoint has invented rows or false origins')
            continue
        if len(inventory)==len(done)+1 and verified_old_rows!=old_rows:raise ValueError('Checkpoint replay is incomplete')
        with db:
            previous=None;count=0
            with dest.open('rb')as stream:
                for line in stream:
                    row=json.loads(line)
                    if row['kind']=='projective_complete':break
                    if row['kind']!='projective_orbit'or len(row['logical_rows'])!=k:raise ValueError('Wrong child domain')
                    key=struct.pack('>'+str(len(row['key']))+'Q',*row['key'])
                    if previous is not None and key<=previous:raise ValueError('Unordered or duplicate native key')
                    previous=key
                    if row['automorphism_order']<=0 or row['orbit_size']<=0 or row['automorphism_order']*row['orbit_size']!=order:raise ValueError('Incorrect orbit weight')
                    db.execute('INSERT INTO orbits VALUES(?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET weight=excluded.weight,aut=excluded.aut WHERE orbits.weight<>excluded.weight OR orbits.aut<>excluded.aut',
                               (key,line,str(row['orbit_size']),str(row['automorphism_order']),start,count))
                    count+=1
            if count!=row['distinct_projective_orbits']:raise ValueError('Truncated native chunk')
            db.execute('INSERT INTO parts VALUES(?,?,?)',(start,rh,oh))
        if len(inventory)%100==0:print(json.dumps(dict(kind='disk_progress',merged_ranges=len(inventory),total_ranges=len(starts))),flush=True)
    if verified_old_rows!=old_rows:raise ValueError('Checkpoint replay did not validate every stored representative')
    # Each unique representative is physically checked exactly once in C++.
    # No graph canonical key or orbit count is changed by this materializer.
    ledger=directory/f'q{k:02}-ledger.jsonl';raw_file=directory/f'q{k:02}-raw.jsonl'
    for target in (ledger,raw_file):
        for stale in directory.glob(target.name+'.building-*'):stale.unlink()
    temp_ledger=ledger.with_name(ledger.name+'.building-'+str(os.getpid()));temp_raw=raw_file.with_name(raw_file.name+'.building-'+str(os.getpid()))
    count=mass=nonzero=nonzero_mass=0;cursor=db.execute('SELECT body FROM orbits ORDER BY key')
    with temp_ledger.open('wb')as lf,temp_raw.open('wb')as rf:
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError('Finite materialization budget exhausted; unique flags retained')
            batch=[json.loads(row[0])for row in cursor.fetchmany(a.validation_batch)]
            if not batch:break
            payload=''.join(' '.join(map(str,row['logical_rows']))+'\n'for row in batch).encode()
            process=old.process_control.start([str(a.validator.resolve()),str(n),str(k)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
            try:
                output,error=process.communicate(payload,timeout=min(remaining,300))
                if process.returncode:raise RuntimeError(error.decode(errors='replace'))
            finally:old.stop(process);old.process_control.finished(process)
            ranks=list(map(int,output.splitlines()))
            if len(ranks)!=len(batch):raise ValueError('Physical validation truncated')
            for row,intrinsic in zip(batch,ranks,strict=True):
                if not 0<=intrinsic<=k:raise ValueError('Impossible intrinsic rank')
                lf.write(old.packed(row));count+=1;mass+=row['orbit_size']
                if intrinsic:
                    raw=dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=intrinsic,d_Z=2,error_coefficient=n*(n-1)//2,
                             orbit_size=row['orbit_size'],logical_rows=row['logical_rows'],check_rows=[(1<<n)-1])
                    rf.write(old.packed(raw));nonzero+=1;nonzero_mass+=row['orbit_size']
        if mass!=expected_mass:raise ValueError(f'Projective mass differs: {mass} != {expected_mass}')
        census=dict(kind='projective_census',coverage='all_projective_unit_isotropic_orbits',n=n,k=k,r=1,quotient_dimension=n-2,
                    projective_representatives=count,weighted_projective=mass,nonzero_representatives=nonzero,weighted_nonzero=nonzero_mass)
        rf.write(old.packed(census))
    for temporary,target in[(temp_ledger,ledger),(temp_raw,raw_file)]:
        if target.exists():
            if sha(target)!=sha(temporary):raise ValueError('Existing immutable materialization differs')
            temporary.unlink()
        else:temporary.replace(target)
    db.close();continuation['sqlite_sha256']=sha(database)
    proof=dict(schema='d2-projective-descent-complete-v1',n=n,k=k,check_rows=[(1<<n)-1],domain=domain,input_orbits=len(rows),
        projective_orbits=count,projective_mass=mass,weighted_parent_incidence=incidence,child_upper_extension_count=divisor,
        expected_projective_mass=mass,census=census,parts=inventory,ledger_sha256=sha(ledger),raw_sha256=sha(raw_file),
        execution_provenance=continuation)
    old.publish(ledger.with_suffix('.proof.json'),old.packed(proof));print(json.dumps(census),flush=True)


if __name__=='__main__':main()
