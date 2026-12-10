"""Bounded and resumable complete n28/r3 control through existing q4 evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
import fcntl
import importlib.util
import json,os,signal,time
from pathlib import Path
import driver,indexed,import_level

HERE=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path);p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True);p.add_argument('--flag-checker',type=Path,required=True)
    p.add_argument('--workers',type=int,default=16);p.add_argument('--worker-mib',type=int,default=2048)
    p.add_argument('--memory-mib',type=int,default=36864);p.add_argument('--segment-size',type=int,default=256)
    p.add_argument('--seconds',type=int,default=1500);p.add_argument('--through',type=int,default=4)
    a=p.parse_args()
    if not 1<=a.through<=4 or a.workers<1 or a.workers*a.worker_mib+2048>a.memory_mib or a.segment_size<1:
        raise ValueError('Invalid finite pilot scope/resources')
    a.output.mkdir(parents=True,exist_ok=True);lock=(a.output/'pilot.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    driver.initialize_process_control();signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.alarm(a.seconds)
    os.environ['D2_NONUNIT_WORKER_MIB']=str(a.worker_mib)
    check=[201392127,63172671,4194240];check_id='n28-r3-c69d246942966745'
    source_paths=[HERE/name for name in ('pilot.py','driver.py','indexed.py','import_level.py','geometry.py','resource_runner.py')]
    source_paths.append(HERE.parent/'staged_production/process_control.py')
    identity=dict(schema='d2-nonunit-distributed-control-v1',n=28,check_space_id=check_id,check_rows=check,
        worker_sha256=driver.digest(a.worker),flag_checker_sha256=driver.digest(a.flag_checker),through=a.through,
        segment_size=a.segment_size,sources={str(path.relative_to(HERE.parent.parent.parent)):driver.digest(path) for path in source_paths},
        references={f'q{q:02}.jsonl':driver.digest(a.reference/f'q{q:02}.jsonl') for q in range(1,a.through+1)})
    import_level.immutable_json(a.output/'inputs.json',identity)
    root=a.output/'ledgers/q00.jsonl'
    if not root.exists():driver.export(a.worker,28,0,check,root,seconds=120)
    ledgers=[root];indexes=[];reports=[];started=time.monotonic()
    for q in range(1,a.through+1):
        parent=ledgers[-1];index_path=a.output/f'indexes/q{q-1:02}/index.json'
        if not index_path.exists():indexed.make_index(parent,index_path.parent,a.segment_size)
        index=indexed.read_index(index_path);indexes.append(index_path)
        assert index['parent_worker_sha256']==identity['worker_sha256']
        directory=a.output/f'shards/q{q:02}';directory.mkdir(parents=True,exist_ok=True)
        paths=[directory/f'shard-{i:06}.jsonl' for i in range(len(index['segments']))]
        def one(i):
            path=paths[i];receipt=path.with_suffix('.receipt.json');segment=index['segments'][i]
            if receipt.exists():
                info=json.loads(receipt.read_text());import_level.verify_execution(info)
                assert info['worker_sha256']==identity['worker_sha256'] and info['index_sha256']==driver.digest(index_path)
                assert info['segment_id']==i and info['segment_sha256']==segment['sha256'] and info['filter']=='on'
                assert info['stdout_sha256']==driver.digest(path)
                return
            if path.exists():raise ValueError('Native output lacks complete receipt; preserve and inspect '+str(path))
            indexed.shard(a.worker,index_path,i,path,'on',seconds=300)
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            iterator=iter(range(len(paths)));pending=set();done_count=0;exhausted=False
            while pending or not exhausted:
                while not exhausted and len(pending)<2*a.workers:
                    i=next(iterator,None)
                    if i is None:exhausted=True
                    else:pending.add(pool.submit(one,i))
                if not pending:continue
                done,pending=wait(pending,return_when=FIRST_COMPLETED)
                for future in done:future.result();done_count+=1
                if done_count%100==0:print(json.dumps(dict(q=q,finished_shards=done_count,total_shards=len(paths))),flush=True)
        child=a.output/f'ledgers/q{q:02}.jsonl'
        import_level.ensure_file_limit(len(paths))
        if not child.exists():driver.merge(parent,paths,child)
        ledgers.append(child)
        chain=import_level.ChainAudit(identity['worker_sha256'],ledgers,indexes)
        audited=chain.audit(child)
        raw=a.output/f'raw/q{q:02}.jsonl'
        if not raw.exists():driver.materialize(a.worker,child,raw,seconds=300)
        raw_receipt=json.loads(raw.with_suffix('.receipt.json').read_text());import_level.verify_execution(raw_receipt)
        assert raw_receipt['worker_sha256']==identity['worker_sha256'] and raw_receipt['parent_sha256']==driver.digest(child)
        assert raw_receipt['stdout_sha256']==driver.digest(raw)
        task=dict(n=28,r=3,k=q,check_rows=check)
        census=import_level.validate_raw(raw,task,audited['header'],audited['weighted_subspaces'])
        reference=[json.loads(line) for line in (a.reference/f'q{q:02}.jsonl').open()]
        assert reference[-1]==census
        current=[json.loads(line) for line in raw.open()];assert current[-1]==census
        # Original full-word checker is an independent graph representation of every physical flag.
        def signatures(rows):
            import subprocess
            data=''.join(' '.join(map(str,[28,3,q,*check,*c['logical_rows']]))+'\n' for c in rows)
            process=driver.process_control.start([str(a.flag_checker.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
            try:
                stdout,stderr=process.communicate(data,timeout=120)
                if process.returncode:raise RuntimeError(stderr)
            finally:
                if process.poll() is None:
                    try:os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    process.wait()
                driver.process_control.finished(process)
            keys=[json.loads(line) for line in stdout.splitlines()];assert len(keys)==len(rows)
            result={}
            for row,key in zip(rows,keys,strict=True):
                k=tuple(key['key_words']);assert k not in result
                result[k]=dict(science={k:v for k,v in row.items() if k not in ('logical_rows','check_rows')},order=key['automorphism_group_order'])
            return result
        assert signatures(current[:-1])==signatures(reference[:-1])
        report=dict(q=q,passed=True,census=census,ledger_sha256=driver.digest(child),raw_sha256=driver.digest(raw),
                    reference_sha256=driver.digest(a.reference/f'q{q:02}.jsonl'),complete_chain_levels=len(chain.complete),
                    matched_by='Original full-word marked-code flag keys; exact weights, candidate fields and entire census',elapsed_seconds=time.monotonic()-started)
        report_path=a.output/f'control-q{q:02}.json'
        if report_path.exists():
            previous=json.loads(report_path.read_text())
            assert {k:v for k,v in previous.items() if k!='elapsed_seconds'}=={k:v for k,v in report.items() if k!='elapsed_seconds'}
            report=previous
        else:import_level.immutable_json(report_path,report)
        reports.append(report)
        print(json.dumps(report),flush=True)
    signal.alarm(0)
    driver.atomic_json(a.output/'control-complete.json',dict(status='PASS',inputs=identity,levels=reports,
        scope='Existing completed q1..q4 control only. No missing q5+ outputs admitted.'))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Verification requires assertions')
    main()
