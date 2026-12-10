"""Shard validated raw levels into bounded chunks with original staged cache identities."""
import argparse
from collections import deque
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from common import atomic,bindings,digest,load_staged

HERE=Path(__file__).resolve().parent


def kill_group(process):
    # Every chunk owns a new session. Cover descendants even after its leader exits.
    for signum in (signal.SIGTERM,signal.SIGKILL):
        try:os.killpg(process.pid,signum)
        except ProcessLookupError:pass
        if signum==signal.SIGTERM:time.sleep(.05)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--selection',type=Path);p.add_argument('--task-index',type=int,action='append')
    p.add_argument('--raw-worker',type=Path,required=True);p.add_argument('--tensor-worker',type=Path,required=True)
    p.add_argument('--staged-root',type=Path,default=HERE.parent/'staged_production')
    p.add_argument('--phase',choices=['canonical','width','process','assemble'],default='process')
    p.add_argument('--shards',type=int,default=1);p.add_argument('--shard-index',type=int,default=0)
    p.add_argument('--chunk-size',type=int,default=32);p.add_argument('--workers',type=int,default=16)
    p.add_argument('--canonical-workers',type=int,default=16);p.add_argument('--width-workers',type=int,default=4)
    p.add_argument('--memory-gib',type=int,default=64);p.add_argument('--python-overhead-gib',type=int,default=1)
    p.add_argument('--candidate-seconds',type=float,default=7200);p.add_argument('--chunk-seconds',type=float,default=14400)
    p.add_argument('--seconds',type=float,default=14400);p.add_argument('--log-root',type=Path)
    a=p.parse_args()
    if min(a.shards,a.chunk_size,a.workers,a.canonical_workers,a.width_workers,a.memory_gib,a.candidate_seconds,a.chunk_seconds,a.seconds)<1 or a.python_overhead_gib<0 or not 0<=a.shard_index<a.shards:raise ValueError('Invalid resource or shard bounds')
    m=load_staged(a.staged_root);m['process_control'].install_handlers()
    signal.signal(signal.SIGALRM,lambda signum,frame:os.kill(os.getpid(),signal.SIGTERM));signal.setitimer(signal.ITIMER_REAL,a.seconds)
    domain=json.loads(a.domain.read_text());domain_hash=digest(a.domain)
    if a.selection:
        selection=json.loads(a.selection.read_text());ids=selection['task_indices']
        if selection['manifest_sha256']!=domain_hash or len(set(ids))!=len(ids) or selection['selected_count']!=len(ids):raise ValueError('Invalid selection identity')
    else:ids=[]
    if a.task_index:
        if ids and not set(a.task_index)<=set(ids):raise ValueError('Requested task is outside selection')
        ids=a.task_index
    if not ids or len(set(ids))!=len(ids) or any(not isinstance(i,int) or not 0<=i<len(domain['tasks']) for i in ids):raise ValueError('Select one or more unique task indices')
    tasks=[domain['tasks'][i] for i in sorted(ids)]
    if any(t['index']!=i or not t['supported'] for i,t in zip(sorted(ids),tasks)):raise ValueError('Unsupported or inconsistent task')
    checks={c['id']:c for c in domain['check_spaces']}
    if any(t['check_space_id'] not in checks or any(t[k]!=checks[t['check_space_id']][k] for k in ('n','r','check_rows')) for t in tasks):raise ValueError('Task does not match its check space')
    a.output=a.output.resolve();a.raw_worker=a.raw_worker.resolve();a.tensor_worker=a.tensor_worker.resolve();a.staged_root=a.staged_root.resolve()
    source_bindings=bindings(a.staged_root);raw_hash=digest(a.raw_worker);tensor_hash=digest(a.tensor_worker)
    batch_sources={f:digest(HERE/f) for f in ['run.py','chunk.py','common.py']}
    run_id=f'{time.time_ns()}-{os.getpid()}-shard{a.shard_index:04}'
    logdir=(a.log_root or a.output/'batched-runs')/run_id;logdir.mkdir(parents=True)
    metadata=dict(schema='d2-batched-candidate-run-v1',domain_sha256=domain_hash,selection_sha256=digest(a.selection) if a.selection else None,raw_worker_sha256=raw_hash,tensor_worker_sha256=tensor_hash,staged_sources=source_bindings,batch_sources=batch_sources,options={k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},task_indices=sorted(ids))
    atomic(logdir/'inputs.json',metadata)
    operations=[] if a.phase=='assemble' else ['canonical','width'] if a.phase=='process' else [a.phase]
    pending={op:deque() for op in operations};missing=[];deferred=[];levels=[];chunk_id=0
    for task in tasks:
        directory=a.output/'raw-cache'/task['check_space_id'];expected=m['raw_stage'].identity(task,domain_hash,raw_hash)
        original=m['raw_stage'].read_cache(directory,expected)
        if original is None:missing.append(task['index']);continue
        level,receipt_path=m['raw_stage'].cache_paths(directory,task['k'])
        started=time.monotonic();receipt,records,census=m['candidate'].load_level(level)
        if receipt!=original:raise ValueError('Raw receipt changed during validation')
        assigned=[i for i in range(len(records)) if i%a.shards==a.shard_index]
        levels.append(dict(task_index=task['index'],candidates=len(records),assigned_candidates=len(assigned),bytes=level.stat().st_size,validation_seconds=time.monotonic()-started,stdout_sha256=receipt['stdout_sha256'],receipt_sha256=digest(receipt_path)))
        for operation in operations:
            items=[]
            for index in assigned:
                raw=records[index];destination=m['pipeline'].candidate_path(a.output,task,index,operation)
                if destination.exists() and m['candidate'].cached(destination,m['candidate'].inputs_for(raw,receipt,operation,a.tensor_worker)) is not None:continue
                items.append(dict(candidate_index=index,raw=raw))
            for begin in range(0,len(items),a.chunk_size):
                part=items[begin:begin+a.chunk_size]
                reserve=(max(m['pipeline'].memory_reservation(x['raw']['intrinsic_k']) for x in part) if operation=='canonical' else 1)+a.python_overhead_gib
                description=dict(chunk_id=chunk_id,task_index=task['index'],operation=operation,candidate_indices=[x['candidate_index'] for x in part],reserved_gib=reserve)
                chunk_id+=1
                if reserve>a.memory_gib:deferred.append(dict(description,state='deferred_memory'));continue
                payload=dict(schema='d2-validated-candidate-chunk-v1',task=task,domain_sha256=domain_hash,output=str(a.output),staged_root=str(a.staged_root),staged_sources=source_bindings,batch_sources=batch_sources,tensor_worker=str(a.tensor_worker),tensor_worker_sha256=tensor_hash,raw_level_path=str(level),level_receipt=receipt,raw_receipt_sha256=digest(receipt_path),operation=operation,items=part)
                path=logdir/'chunks'/f'{description["chunk_id"]:08d}.json';atomic(path,payload)
                description.update(payload=str(path),payload_sha256=digest(path));pending[operation].append(description)
    atomic(logdir/'validated-levels.json',dict(levels=levels,missing_tasks=missing,deferred=deferred,total_chunks=chunk_id))
    active={};finished=[];used_memory=0;op_active={op:0 for op in operations};turn=0
    peak_workers=peak_memory=0;peak_operations={op:0 for op in operations}
    caps={'canonical':a.canonical_workers,'width':a.width_workers}
    try:
        while active or any(pending.values()):
            scheduled=True
            while scheduled and len(active)<a.workers:
                scheduled=False
                for offset in range(len(operations)):
                    op=operations[(turn+offset)%len(operations)]
                    if not pending[op] or op_active[op]>=caps[op]:continue
                    job=pending[op][0]
                    if used_memory+job['reserved_gib']>a.memory_gib:continue
                    pending[op].popleft();progress=logdir/'progress'/f'{job["chunk_id"]:08d}.json';progress.parent.mkdir(exist_ok=True)
                    command=[sys.executable,'-B',str(HERE/'chunk.py'),job['payload'],'--sha256',job['payload_sha256'],'--candidate-seconds',str(a.candidate_seconds),'--progress',str(progress)]
                    log=(logdir/'chunks'/f'{job["chunk_id"]:08d}.log').open('w')
                    process=m['process_control'].start(command,separate_group=True,stdout=log,stderr=subprocess.STDOUT)
                    active[process.pid]=(process,job,time.monotonic(),log,progress);used_memory+=job['reserved_gib'];op_active[op]+=1;scheduled=True;turn=(turn+offset+1)%len(operations)
                    peak_workers=max(peak_workers,len(active));peak_memory=max(peak_memory,used_memory)
                    peak_operations[op]=max(peak_operations[op],op_active[op])
                    break
            for pid,(process,job,started,log,progress) in list(active.items()):
                timeout=time.monotonic()-started>a.chunk_seconds
                if process.poll() is None and not timeout:continue
                if timeout:kill_group(process)
                code=process.wait();kill_group(process);m['process_control'].finished(process);log.close()
                record=dict(job,state='timeout' if timeout else 'complete' if code==0 else 'failed',exit_code=code,elapsed_seconds=time.monotonic()-started,progress=str(progress))
                finished.append(record);print(json.dumps(record),flush=True)
                used_memory-=job['reserved_gib'];op_active[job['operation']]-=1;del active[pid]
                atomic(logdir/'progress.json',dict(completed_chunks=len(finished),last_finished=record,active_chunks=[x[1]['chunk_id'] for x in active.values()],memory_reserved_gib=used_memory))
            if active:time.sleep(.05)
            elif any(pending.values()):
                # A just-finished chunk may have released the last reserved
                # memory after this iteration's scheduling pass. Retry with
                # the now-empty allocation; every queued job fits on its own.
                if used_memory or any(op_active.values()):raise RuntimeError('Inconsistent released resource accounting')
    finally:
        for process,job,started,log,progress in active.values():
            kill_group(process);process.wait();m['process_control'].finished(process);log.close()
    assembled=[]
    if a.phase in ['process','assemble']:
        # Concurrent shards serialize task publication, while scientific assembly
        # reads the original complete ledger and validates every candidate cache.
        import fcntl
        for task in tasks:
            lock=a.output/'assembly-locks'/f'task-{task["index"]:06}.lock';lock.parent.mkdir(parents=True,exist_ok=True)
            with lock.open('a') as f:
                fcntl.flock(f,fcntl.LOCK_EX)
                if m['pipeline'].assemble(task,domain_hash,a.raw_worker,a.tensor_worker,a.output):assembled.append(task['index'])
    signal.setitimer(signal.ITIMER_REAL,0)
    success=not missing and not deferred and all(x['state']=='complete' for x in finished)
    if a.phase=='assemble' or (a.phase=='process' and a.shards==1):success &=len(assembled)==len(tasks)
    atomic(logdir/'result.json',dict(inputs=metadata,levels=levels,chunks=finished,missing_tasks=missing,deferred=deferred,assembled_task_indices=assembled,shard_complete=bool(success),all_selected_tasks_assembled=len(assembled)==len(tasks),peak_running_chunks=peak_workers,peak_reserved_gib=peak_memory,peak_running_by_operation=peak_operations))
    print(json.dumps(dict(shard_complete=bool(success),assembled_tasks=assembled,log_directory=str(logdir))))
    return 0 if success else 1


if __name__=='__main__':raise SystemExit(main())
