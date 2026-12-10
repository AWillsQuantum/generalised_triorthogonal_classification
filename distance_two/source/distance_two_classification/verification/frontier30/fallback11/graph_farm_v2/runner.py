"""Bounded portable q11 graph farm; only exact positive maps are returned.

Benchmark mode replays known examples at two concurrency levels and makes no
classification claim. Production mode uses the same immutable legacy worker on
source-bound sparse queries. Individual successful results are immutable caches.
"""
import argparse,concurrent.futures,hashlib,json,os,signal,subprocess,sys,threading,time
from pathlib import Path

H=Path(__file__).resolve().parent
NATIVE='tensor-worker-length31'

def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def write(p,v):
    body=packed(v)
    if p.exists():assert p.read_bytes()==body;return
    tmp=p.with_name('.'+p.name+'.'+str(os.getpid())+'.writing');tmp.write_bytes(body);os.link(tmp,p);tmp.unlink()
def stop(child):
    for sig in(signal.SIGTERM,signal.SIGKILL):
        try:os.killpg(child.pid,sig)
        except ProcessLookupError:pass
        if sig==signal.SIGTERM:time.sleep(.2)
    child.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=Path);p.add_argument('manifest_sha256');p.add_argument('output',type=Path)
    p.add_argument('--seconds',type=int,default=1080);p.add_argument('--native-seconds',type=int,default=180)
    p.add_argument('--workers',type=int,default=96);p.add_argument('--memory-mib',type=int,default=4096);p.add_argument('--total-memory-mib',type=int,default=393216)
    a=p.parse_args();assert __debug__ and sys.platform.startswith('linux') and 0<a.seconds<=3600 and 0<a.native_seconds<=900
    assert 1<=a.workers<=128 and a.memory_mib>=256 and a.workers*a.memory_mib<=a.total_memory_mib
    if os.environ.get('SLURM_MEM_PER_NODE','0').isdigit()and int(os.environ.get('SLURM_MEM_PER_NODE','0')):
        assert a.total_memory_mib<=int(os.environ['SLURM_MEM_PER_NODE'])
    if 'SLURM_CPUS_PER_TASK'in os.environ:assert a.workers<=int(os.environ['SLURM_CPUS_PER_TASK'])
    assert sha(a.package/'manifest.json')==a.manifest_sha256;manifest=read(a.package/'manifest.json')
    assert manifest['schema']=='d2-q11-positive-graph-farm-release-v2'
    expected={NATIVE,NATIVE+'.build.json','runner.py','bound_exec.py','codec.py','process_control.py','queries.json'}
    assert set(manifest['files'])==expected
    for name,pin in manifest['files'].items():assert sha(a.package/name)==pin
    assert sha(Path(__file__).resolve())==manifest['files']['runner.py']
    build=read(a.package/(NATIVE+'.build.json'));assert build['binary_sha256']==manifest['files'][NATIVE]
    sys.path.insert(0,str(a.package));import codec,process_control
    assert sha(Path(codec.__file__))==manifest['files']['codec.py']and sha(Path(process_control.__file__))==manifest['files']['process_control.py']
    queries=read(a.package/'queries.json');assert queries['schema']=='d2-q11-sparse-graph-queries-v2'and queries['complete_physical_domain']is False
    benchmark=queries['purpose']=='known-output-resource-benchmark';assert benchmark or queries['purpose']=='fresh-positive-fallback-maps'
    if benchmark:assert a.workers==96
    tasks=queries['queries'];assert tasks and len(tasks)<=100000
    for i,q in enumerate(tasks):
        assert q['query_id']==i and len(q['rows'])==11
        codec.replay(30,11,q['rows'],dict(status=2,intrinsic=11));assert codec.words(q['rows'])==q['words']
        if benchmark:assert len(q['expected_words'])==4
        else:assert q['source_bindings']
    process_control.install_handlers();start=time.monotonic();deadline=start+a.seconds;a.output.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock=(a.output/'farm.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def validate(q,g):
        assert g['intrinsic_k']==11 and g['canonicalization']=='pairing-product-graph-v1'
        basis=g['witness']['basis_in_logical_rows'];assert len(basis)==11 and all(0<v<2048 for v in basis)and codec.rank(basis)==11
        assert codec.words(codec.transform(q['rows'],basis))==g['output_words']
        if benchmark:assert g['output_words']==q['expected_words']
    def phase(workers):
        folder=a.output/('benchmark-w%03d'%workers if benchmark else'production')
        if benchmark and folder.exists()and not(folder/'graphs.json').exists():folder.rename(folder.with_name(folder.name+'.incomplete-'+str(time.time_ns())))
        folder.mkdir(exist_ok=True)
        phase_start=time.monotonic();active={};mutex=threading.Lock();peaks=dict(active=0,sampled_resident_kib=0);monitor_stop=threading.Event();failed=threading.Event()
        def monitor():
            while not monitor_stop.wait(.5):
                with mutex:pids=list(active)
                total=0
                for pid in pids:
                    try:
                        for line in Path('/proc/%d/status'%pid).read_text().splitlines():
                            if line.startswith('VmRSS:'):total+=int(line.split()[1]);break
                    except OSError:pass
                peaks['sampled_resident_kib']=max(peaks['sampled_resident_kib'],total)
        watcher=threading.Thread(target=monitor,daemon=True);watcher.start()
        def one(q):
            path=folder/('%06d.json'%q['query_id'])
            if path.exists():
                record=read(path);assert record['schema']=='d2-q11-positive-graph-result-v2'and record['manifest_sha256']==a.manifest_sha256 and record['query']==q
                assert record['native_worker_sha256']==manifest['files'][NATIVE]and record['native_build_sha256']==manifest['files'][NATIVE+'.build.json']
                validate(q,record['graph']);return record,True
            remaining=deadline-time.monotonic();assert remaining>0 and not process_control.STOP.is_set()
            command=[sys.executable,'-B',str(a.package/'bound_exec.py'),str(a.memory_mib),str((a.package/NATIVE).resolve()),'--witness','11',*map(str,q['rows'])]
            with mutex:
                if failed.is_set():raise RuntimeError('Farm has failed; no new native process may start')
                child=process_control.start(command,separate_group=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                active[child.pid]=True;peaks['active']=max(peaks['active'],len(active))
            begun=time.monotonic()
            try:
                out,err=child.communicate(timeout=min(a.native_seconds,remaining));assert child.returncode==0,err[-4096:]
                graph=json.loads(out);validate(q,graph)
                record=dict(schema='d2-q11-positive-graph-result-v2',manifest_sha256=a.manifest_sha256,query=q,graph=graph,
                            native_worker_sha256=manifest['files'][NATIVE],native_build_sha256=manifest['files'][NATIVE+'.build.json'],seconds=time.monotonic()-begun,memory_mib=a.memory_mib)
                write(path,record);return record,False
            except BaseException:stop(child);raise
            finally:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                with mutex:active.pop(child.pid,None)
                process_control.finished(child)
        records=[];reused=0;iterator=iter(tasks);pending={};pool=concurrent.futures.ThreadPoolExecutor(max_workers=workers)
        try:
            while True:
                while len(pending)<workers:
                    q=next(iterator,None)
                    if q is None:break
                    if time.monotonic()>=deadline or process_control.STOP.is_set():raise TimeoutError('Farm deadline')
                    pending[pool.submit(one,q)]=q['query_id']
                if not pending:break
                done,_=concurrent.futures.wait(pending,timeout=.5,return_when=concurrent.futures.FIRST_COMPLETED)
                if time.monotonic()>=deadline:raise TimeoutError('Farm deadline')
                for future in done:
                    del pending[future];record,old=future.result();records.append(record);reused+=old
        except BaseException:
            for future in pending:future.cancel()
            with mutex:failed.set();pids=list(active)
            for pid in pids:
                try:os.killpg(pid,signal.SIGKILL)
                except ProcessLookupError:pass
            raise
        finally:pool.shutdown(wait=True,cancel_futures=True);monitor_stop.set();watcher.join()
        records.sort(key=lambda r:r['query']['query_id']);assert [r['query']['query_id']for r in records]==list(range(len(tasks)))
        previous=folder/'graphs.json'
        if previous.exists():
            old=read(previous);assert old['manifest_sha256']==a.manifest_sha256 and old['records']==records;return old
        report=dict(schema='d2-q11-positive-graph-farm-results-v2',status='PASS',manifest_sha256=a.manifest_sha256,queries_sha256=manifest['files']['queries.json'],purpose=queries['purpose'],records=records,
                    complete_physical_domain=False,complete_for_selected_queries=True,workers=workers,memory_mib=a.memory_mib,total_memory_mib=a.total_memory_mib,
                    fresh_queries=len(records)-reused,reused_queries=reused,maximum_live_native=peaks['active'],sampled_peak_resident_mib=peaks['sampled_resident_kib']/1024,
                    rss_sample_interval_seconds=.5,seconds=time.monotonic()-phase_start,scope='Positive explicit graph/basis maps only. No physical census, negative equivalence, or exhaustive output coverage is asserted.')
        if benchmark:assert reused==0 and peaks['active']==min(workers,len(tasks))
        write(previous,report);return report
    phases=[32,96]if benchmark else[a.workers]
    assert max(phases)*a.memory_mib<=a.total_memory_mib
    reports=[phase(w)for w in phases]
    if benchmark:
        for q in range(len(tasks)):assert reports[0]['records'][q]['graph']['output_words']==reports[1]['records'][q]['graph']['output_words']
    result=dict(schema='d2-q11-graph-farm-completion-v2',status='PASS',manifest_sha256=a.manifest_sha256,purpose=queries['purpose'],queries=len(tasks),complete_physical_domain=False,
                phases=[dict(workers=r['workers'],file=('benchmark-w%03d'%r['workers']if benchmark else'production')+'/graphs.json',sha256=sha(a.output/(('benchmark-w%03d'%r['workers']if benchmark else'production')+'/graphs.json')),seconds=r['seconds'],maximum_live_native=r['maximum_live_native'],sampled_peak_resident_mib=r['sampled_peak_resident_mib'])for r in reports],
                scope='Resource qualification on known outputs'if benchmark else'Finite source-bound positive graph maps; unchanged final independent publisher recheck remains required.')
    write(a.output/'complete.json',result);print(json.dumps(result),flush=True)

if __name__=='__main__':main()
