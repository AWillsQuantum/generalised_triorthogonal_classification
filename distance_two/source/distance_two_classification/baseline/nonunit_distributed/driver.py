"""Isolated full-parent ledgers, deterministic range shards and exact stream merging."""
import argparse
import fcntl
import hashlib
import heapq
import math
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'staged_production'))
import process_control
_CONTROL_READY=False


def initialize_process_control():
    global _CONTROL_READY
    if not _CONTROL_READY:
        if threading.current_thread()is not threading.main_thread():
            raise RuntimeError('Initialize process control in the main thread before launching shards')
        process_control.install_handlers();_CONTROL_READY=True


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
    return h.hexdigest()


def atomic_json(path,value):
    temporary=path.with_name(path.name+'.partial')
    temporary.write_text(json.dumps(value,indent=2)+'\n');temporary.replace(path)


def ledger(path):
    with path.open() as f:
        header=json.loads(next(f))
        assert header['kind']=='ledger' and header['schema']=='d2-full-orbit-ledger-v1'
        yield header
        previous=None;count=0
        for line in f:
            row=json.loads(line);assert row['kind']=='orbit' and row['id']==count
            key=tuple(row['key']);assert previous is None or previous<key
            assert len(row['rows'])==header['q']
            assert row['automorphism_order']*row['orbit_size']==header['support_order']
            previous=key;count+=1;yield row
        assert count==header['orbit_count']


def checked_parent(path):
    iterator=ledger(path);header=next(iterator)
    receipt_path=path.with_suffix('.receipt.json')
    receipt=json.loads(receipt_path.read_text())
    assert receipt['schema']=='d2-full-orbit-ledger-receipt-v1'
    assert receipt['stdout_sha256']==digest(path) and receipt['header']==header
    return iterator,header,receipt,digest(receipt_path)


def native(worker,arguments,output,lines=(),seconds=300):
    initialize_process_control()
    memory=int(os.environ.get('D2_NONUNIT_WORKER_MIB','2048'))
    if not 64<=memory<=65536:raise ValueError('Invalid per-worker memory cap')
    output.parent.mkdir(parents=True,exist_ok=True)
    temporary=output.with_name(output.name+'.partial')
    stdin_path=output.with_name(output.name+'.stdin.partial')
    started=time.monotonic()
    process=None
    with output.with_suffix('.lock').open('w') as lock:
        while True:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                if time.monotonic()-started>=seconds:raise TimeoutError('Output lock exceeded deadline')
                time.sleep(.02)
        if output.exists() or output.with_suffix('.receipt.json').exists():
            raise ValueError('Refusing to replace existing artifact: '+str(output))
        try:
            # Spool validated input to a regular file: a native child that
            # never reads stdin cannot block Python before its timed wait.
            with stdin_path.open('w')as stdin:
                for line in lines:
                    if time.monotonic()-started>=seconds:raise TimeoutError('Input preparation exceeded deadline')
                    stdin.write(line)
            remaining=seconds-(time.monotonic()-started)
            if remaining<=0:raise TimeoutError('Input preparation exceeded deadline')
            with stdin_path.open()as stdin,temporary.open('w') as stdout,output.with_suffix('.log').open('w') as stderr:
                process=process_control.start([sys.executable,'-B',str(HERE/'resource_runner.py'),str(memory),str(worker.resolve()),*map(str,arguments)],stdin=stdin,
                                              stdout=stdout,stderr=stderr,text=True,separate_group=True)
                try:
                    code=process.wait(timeout=remaining)
                except BaseException:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    process.wait();raise
            if code:raise RuntimeError('Native worker failed: '+str(output.with_suffix('.log')))
            temporary.replace(output)
        finally:
            if process is not None:process_control.finished(process)
            if temporary.exists():temporary.unlink()
            if stdin_path.exists():stdin_path.unlink()
    return dict(worker_sha256=digest(worker),command=list(map(str,arguments)),elapsed_seconds=time.monotonic()-started,
                stdout_sha256=digest(output),process_control_sha256=digest(HERE.parent/'staged_production/process_control.py'),
                driver_sha256=digest(Path(__file__)),resource_runner_sha256=digest(HERE/'resource_runner.py'),memory_limit_mib=memory,
                memory_limit_kind='address_space_linux' if sys.platform.startswith('linux') else 'none_local_control')


def export(worker,n,q,checks,output,seconds=300,threads=1):
    if not 1<=threads<=128:raise ValueError("Invalid export threads")
    os.environ["D2_UNIT_EXPORT_THREADS"]=str(threads)
    info=native(worker,['export',n,q,*checks],output,seconds=seconds)
    rows=ledger(output);header=next(rows)
    count=sum(1 for row in rows);assert count==header['orbit_count']
    info.update(export_threads=threads,schema='d2-full-orbit-ledger-receipt-v1',scope='ALL isotropic orbits, including nonprojective and zero-output parents',header=header)
    atomic_json(output.with_suffix('.receipt.json'),info)
    return info


def shard(worker,parent,output,start,stop,filter_mode='on',seconds=300):
    iterator,header,receipt,parent_receipt_hash=checked_parent(parent)
    parent_hash=receipt['stdout_sha256']
    assert 0<=start<=stop<=header['orbit_count']
    def lines():
        for row in iterator:
            if start<=row['id']<stop:
                yield ' '.join(map(str,[row['id'],*row['rows']]))+'\n'
    args=['shard',header['n'],header['q']+1,header['orbit_count'],start,stop,filter_mode,*header['checks']]
    info=native(worker,args,output,lines(),seconds)
    with output.open() as f:
        child_header=json.loads(next(f));previous=None;count=0;stats=None
        for line in f:
            item=json.loads(line)
            if item['kind']=='statistics':stats=item;continue
            assert stats is None and item['kind']=='orbit' and item['id']==count
            key=tuple(item['key']);assert previous is None or previous<key
            assert start<=item['parent_id']<stop
            assert item['automorphism_order']*item['orbit_size']==header['support_order']
            previous=key;count+=1
    assert stats and stats['start']==start and stats['stop']==stop and stats['filter']==filter_mode
    assert count==child_header['orbit_count']
    assert all(child_header[k]==header[k]for k in ('n','r','checks','support_order','quotient_dimension'))
    assert child_header['q']==header['q']+1
    info.update(schema='d2-orbit-parent-shard-receipt-v1',parent_sha256=parent_hash,
                parent_receipt_sha256=parent_receipt_hash,parent_count=header['orbit_count'],
                start=start,stop=stop,filter=filter_mode,header=child_header,statistics=stats)
    atomic_json(output.with_suffix('.receipt.json'),info)
    return info


def merge(parent,shards,output):
    if output.exists():raise ValueError('Refusing to replace merged ledger')
    parent_rows,parent_header,parent_receipt,parent_receipt_hash=checked_parent(parent)
    for row in parent_rows:pass
    parent_hash=parent_receipt['stdout_sha256'];infos=[]
    for path in shards:
        info=json.loads(path.with_suffix('.receipt.json').read_text())
        assert info['schema']=='d2-orbit-parent-shard-receipt-v1'
        assert info['stdout_sha256']==digest(path) and info['parent_sha256']==parent_hash
        assert info['parent_receipt_sha256']==parent_receipt_hash
        assert info['parent_count']==parent_header['orbit_count']
        assert all(info[k]==info['statistics'][k]for k in ('start','stop','filter','parent_count'))
        assert all(info['header'][k]==parent_header[k]for k in ('n','r','checks','support_order','quotient_dimension'))
        assert info['header']['q']==parent_header['q']+1
        infos.append((info,path))
    infos.sort(key=lambda x:x[0]['start'])
    boundary=0
    for info,path in infos:
        assert info['start']==boundary
        boundary=info['stop']
    assert boundary==parent_header['orbit_count']
    assert len({info['worker_sha256']for info,path in infos})==1
    assert len({info['filter']for info,path in infos})==1
    streams=[];heap=[];seen_keys=[None]*len(infos);seen_counts=[0]*len(infos)
    def advance(i):
        line=streams[i].readline()
        assert line,'Truncated shard'
        row=json.loads(line)
        if row['kind']=='statistics':
            assert seen_counts[i]==infos[i][0]['header']['orbit_count']
            assert row==infos[i][0]['statistics'] and not streams[i].readline();return
        assert row['kind']=='orbit' and row['id']==seen_counts[i]
        seen_counts[i]+=1
        assert infos[i][0]['start']<=row['parent_id']<infos[i][0]['stop']
        assert row['automorphism_order']*row['orbit_size']==parent_header['support_order']
        key=tuple(row['key']);assert seen_keys[i] is None or seen_keys[i]<key
        seen_keys[i]=key;heapq.heappush(heap,(key,i,row))
    body=output.with_name(output.name+'.body.partial');output.parent.mkdir(parents=True,exist_ok=True)
    count=0;duplicates=0;weighted=0
    try:
        for i,(info,path) in enumerate(infos):
            stream=path.open();streams.append(stream);assert json.loads(next(stream))==info['header'];advance(i)
        with body.open('w') as out:
            while heap:
                key=heap[0][0];equal=[]
                while heap and heap[0][0]==key:
                    _,i,row=heapq.heappop(heap);equal.append(row);advance(i)
                best=min(equal,key=lambda row:(row['parent_id'],row['extension_id']))
                assert len({row['automorphism_order']for row in equal})==1
                assert len({row['orbit_size']for row in equal})==1
                best=dict(best,id=count);count+=1;duplicates+=len(equal)-1;weighted+=best['orbit_size']
                out.write(json.dumps(best,separators=(',',':'))+'\n')
        header=dict(parent_header,q=parent_header['q']+1,orbit_count=count)
        temporary=output.with_name(output.name+'.partial')
        with temporary.open('w') as out,body.open() as inp:
            out.write(json.dumps(header,separators=(',',':'))+'\n');shutil.copyfileobj(inp,out)
        temporary.replace(output)
    finally:
        for stream in streams:stream.close()
        if body.exists():body.unlink()
    info=dict(schema='d2-full-orbit-ledger-receipt-v1',scope='ALL isotropic child orbits from complete disjoint parent coverage',
              parent_sha256=parent_hash,parent_receipt_sha256=parent_receipt_hash,stdout_sha256=digest(output),header=header,
              worker_sha256=infos[0][0]['worker_sha256'],filter=infos[0][0]['filter'],weighted_subspaces=weighted,
              global_duplicate_children=duplicates,earliest_origin_rule='minimum(global parent ID, extension orbit ordinal)',
              shards=[dict(path=str(path),receipt_sha256=digest(path.with_suffix('.receipt.json')),stdout_sha256=info['stdout_sha256'])for info,path in infos])
    atomic_json(output.with_suffix('.receipt.json'),info)
    return info


def materialize(worker,parent,output,seconds=300):
    iterator,header,receipt,parent_receipt_hash=checked_parent(parent)
    def lines():
        for row in iterator:yield ' '.join(map(str,[row['id'],*row['rows']]))+'\n'
    info=native(worker,['materialize',header['n'],header['q'],header['orbit_count'],*header['checks']],output,lines(),seconds)
    info.update(schema='d2-materialized-raw-level-v1',parent_sha256=receipt['stdout_sha256'],parent_receipt_sha256=parent_receipt_hash)
    atomic_json(output.with_suffix('.receipt.json'),info)
    return info


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    e=sub.add_parser('export');e.add_argument('output',type=Path);e.add_argument('--n',type=int,required=True);e.add_argument('--q',type=int,required=True);e.add_argument('--checks',type=int,nargs='+',required=True);e.add_argument('--threads',type=int,default=1)
    s=sub.add_parser('shard');s.add_argument('parent',type=Path);s.add_argument('output',type=Path);s.add_argument('--start',type=int,required=True);s.add_argument('--stop',type=int,required=True);s.add_argument('--filter',choices=['on','off'],default='on')
    m=sub.add_parser('merge');m.add_argument('parent',type=Path);m.add_argument('output',type=Path);m.add_argument('shards',type=Path,nargs='+')
    z=sub.add_parser('materialize');z.add_argument('parent',type=Path);z.add_argument('output',type=Path)
    for parser in (e,s,z):parser.add_argument('--worker',type=Path,required=True);parser.add_argument('--seconds',type=int,default=300)
    a=p.parse_args()
    if a.mode=='export':result=export(a.worker,a.n,a.q,a.checks,a.output,a.seconds,a.threads)
    elif a.mode=='shard':result=shard(a.worker,a.parent,a.output,a.start,a.stop,a.filter,a.seconds)
    elif a.mode=='merge':result=merge(a.parent,a.shards,a.output)
    else:result=materialize(a.worker,a.parent,a.output,a.seconds)
    print(json.dumps(result))


if __name__=='__main__':main()
