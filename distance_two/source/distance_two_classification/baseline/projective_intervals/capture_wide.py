"""Bounded projective-only streams with immutable per-level completion receipts."""
import argparse
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
import fcntl,hashlib,json,os,signal,subprocess,sys,threading,time
from pathlib import Path
import process_control

HERE=Path(__file__).resolve().parent
def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(path,data):
    if path.exists():
        assert path.read_bytes()==data,path
        return
    temp=path.with_name(path.name+f'.tmp-{os.getpid()}-{threading.get_ident()}')
    temp.write_bytes(data);temp.replace(path)
def stop(process):
    try:os.killpg(process.pid,signal.SIGKILL)
    except ProcessLookupError:pass

def monitor_local_rss(process,limit_mib,finished):
    while not finished.wait(.25) and process.poll() is None:
        try:
            result=subprocess.run(['/bin/ps','-o','rss=','-p',str(process.pid)],capture_output=True,text=True,timeout=1)
            if result.returncode==0 and result.stdout.strip() and int(result.stdout.strip())>limit_mib*1024:
                stop(process);return
        except (ValueError,subprocess.TimeoutExpired):
            stop(process);return


def capture(group,worker,output,common,args):
    h=group['check_space_id'];tasks=group['tasks'];first=tasks[0]
    assert len({t['index'] for t in tasks})==len(tasks)
    assert all(t['check_space_id']==h and t['n']==30 and t['r']==first['r'] and t['check_rows']==first['check_rows'] and t['supported'] for t in tasks)
    assert 5<=first['r']<=14 and first['r']==len(first['check_rows'])
    assert [t['k'] for t in tasks]==sorted({t['k'] for t in tasks})
    target=max(t['k'] for t in tasks);assert target<=15-first['r']<=13
    folder=output/h;folder.mkdir(parents=True,exist_ok=True)
    inputs=dict(common,check_space_id=h,check_rows=first['check_rows'],n=30,r=first['r'],target_k=target,required_tasks=tasks)
    lock=(folder/'capture.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    done=folder/'complete.json'
    if done.exists():
        previous=json.loads(done.read_bytes());assert previous['inputs']==inputs
        assert all(sha(folder/name)==digest for name,digest in previous['levels'].items())
        return dict(check_space_id=h,state='cached',elapsed_seconds=0,target_k=target)
    started=time.monotonic();process=None;timer=None;temporary=None;stream=None;monitor=None;monitor_done=threading.Event()
    environment=dict(os.environ,D2_PREFIX_THREADS=str(args.threads),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    if sys.platform=='darwin':
        if not args.local_rss_monitor:raise ValueError('Darwin requires explicit RSS monitoring')
        environment['D2_NONUNIT_LOCAL_CONTROL']='1'
    else:environment.pop('D2_NONUNIT_LOCAL_CONTROL',None)
    command=[sys.executable,'-B',str(HERE/'resource_runner.py'),str(args.worker_mib),str(worker),str(first['n']),str(target),*map(str,first['check_rows'])]
    execution=dict(augmentation_threads=args.threads,native_seconds=args.seconds,worker_memory_limit_mib=args.worker_mib,
                   memory_limit_kind='address_space_linux' if sys.platform.startswith('linux') else 'rss_monitor_darwin',
                   rss_monitor_interval_seconds=.25 if sys.platform=='darwin' else None)
    try:
        levels={};expected=1;count=weight=0;candidates=0
        with (folder/'worker.log').open('a') as errors:
            process=process_control.start(command,stdout=subprocess.PIPE,stderr=errors,env=environment,separate_group=True)
            timer=threading.Timer(args.seconds,stop,args=(process,));timer.daemon=True;timer.start()
            if sys.platform=='darwin':
                monitor=threading.Thread(target=monitor_local_rss,args=(process,args.worker_mib,monitor_done),daemon=True);monitor.start()
            for line in process.stdout:
                record=json.loads(line)
                assert all(record[k]==v for k,v in [('n',30),('r',first['r']),('k',expected)])
                if stream is None:
                    temporary=folder/f'q{expected:02}.building-{os.getpid()}'
                    stream=temporary.open('wb')
                stream.write(line)
                if record['kind']=='raw_candidate':
                    assert record['check_rows']==first['check_rows'] and record['d_Z']==2 and record['orbit_size']>0
                    count+=1;weight+=record['orbit_size'];candidates+=1
                    continue
                assert record['kind']=='projective_census' and record['mode']=='orbits'
                assert not {'weighted_subspaces','representatives'}.intersection(record)
                assert count==record['nonzero_representatives'] and weight==record['weighted_nonzero']
                assert count<=record['projective_representatives']<=record['visited_representatives']
                assert weight<=record['weighted_projective']<=record['weighted_visited_subspaces']
                stream.close();stream=None
                name=f'q{expected:02}.jsonl';path=folder/name;digest=sha(temporary)
                if path.exists():assert sha(path)==digest;temporary.unlink()
                else:temporary.replace(path)
                temporary=None;levels[name]=digest
                receipt=dict(schema='d2-projective-interval-level-v1',inputs=inputs,k=expected,
                    stdout_sha256=digest,projective_census=record,execution=execution,
                    semantics='Exact projective/nonzero counts. Visited isotropic counts are target-K-dependent and are not full isotropic census.')
                receipt_path=path.with_suffix('.receipt.json')
                if receipt_path.exists():
                    old=json.loads(receipt_path.read_bytes())
                    assert {k:v for k,v in old.items() if k!='execution'}=={k:v for k,v in receipt.items() if k!='execution'}
                else:publish(receipt_path,encoded(receipt))
                expected+=1;count=weight=0
            assert process.wait()==0, 'Native deadline, memory cap or worker failure; completed levels remain cached'
        assert expected==target+1 and stream is None
        publish(done,encoded(dict(schema='d2-coincident-column-projective-levels-v1',inputs=inputs,levels=levels)))
        return dict(check_space_id=h,state='complete',target_k=target,positive_candidates=candidates,elapsed_seconds=time.monotonic()-started)
    finally:
        if timer is not None:timer.cancel()
        monitor_done.set()
        if monitor is not None:monitor.join(timeout=2)
        if process is not None:
            stop(process)
            if process.poll() is None:process.wait()
            process_control.finished(process)
        if stream is not None:stream.close()
        if temporary is not None and temporary.exists():temporary.unlink()
        lock.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('lane',type=Path);p.add_argument('worker',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=1);p.add_argument('--threads',type=int,default=1)
    p.add_argument('--worker-mib',type=int,default=8192);p.add_argument('--memory-mib',type=int,default=10240)
    p.add_argument('--seconds',type=int,default=900);p.add_argument('--job-seconds',type=int,default=3300)
    p.add_argument('--local-rss-monitor',action='store_true');a=p.parse_args()
    if not __debug__ or min(a.workers,a.threads,a.seconds,a.job_seconds)<1 or a.workers*a.worker_mib+2048>a.memory_mib:raise ValueError('Invalid verification/resource configuration')
    process_control.install_handlers();signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.alarm(a.job_seconds)
    worker=a.worker.resolve();build=worker.with_suffix('.build.json');assert sha(worker)==json.loads(build.read_bytes())['binary_sha256']
    lane=json.loads(a.lane.read_bytes());assert lane['length']==30 and lane['schema']=='d2-projective-interval-lane-v1'
    groups=lane['groups'];assert len(groups)==len({g['check_space_id'] for g in groups})
    common=dict(domain_sha256=lane['domain_sha256'],index_manifest_sha256=lane['index_manifest_sha256'],proof_manifest_sha256=lane['proof_manifest_sha256'],lane_sha256=sha(a.lane),
        binary_sha256=sha(worker),build_sha256=sha(build),driver_sha256=sha(Path(__file__)),dependency_sha256={name:sha(HERE/name) for name in ('process_control.py','resource_runner.py')})
    a.output.mkdir(parents=True,exist_ok=True);results=[];iterator=iter(groups);finished=False
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        pending={}
        while pending or not finished:
            while not finished and len(pending)<2*a.workers:
                group=next(iterator,None)
                if group is None:finished=True
                else:pending[pool.submit(capture,group,worker,a.output,common,a)]=group['check_space_id']
            if not pending:continue
            done,_=wait(pending,return_when=FIRST_COMPLETED)
            for future in done:
                name=pending.pop(future)
                try:result=future.result()
                except Exception as error:result=dict(check_space_id=name,state='failed',error=str(error))
                results.append(result);print(json.dumps(result),flush=True)
    signal.alarm(0);passed=all(r['state'] in ('cached','complete') for r in results)
    publish(a.output/f'run-{time.time_ns()}.json',encoded(dict(passed=passed,inputs=common,results=results)))
    return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
