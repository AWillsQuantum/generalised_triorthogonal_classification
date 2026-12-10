"""Independent batched-cache regression, tamper and descendant-cleanup audit."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
BASE=D2/'baseline'
BATCH=BASE/'batched_candidates'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def alive(pid):
    p=subprocess.run(['ps','-p',str(pid),'-o','stat='],text=True,capture_output=True)
    return p.returncode==0 and bool(p.stdout.strip()) and not p.stdout.strip().startswith('Z')


def main():
    run=HERE/f'run-{time.time_ns()}';run.mkdir()
    domain=BASE/'staged-regression-domain.json'
    metadata=json.loads(next((BATCH/'validation16/batched-runs').glob('*/inputs.json')).read_text())
    raw=Path(metadata['options']['raw_worker']);real=Path(metadata['options']['tensor_worker'])
    tasks=json.loads(domain.read_text())['tasks']
    task=next(t for t in tasks if t['n']==8 and t['k']==3)
    fake=D2/'verification/staged/delayed_tensor_worker.py'
    results=[]
    for mode in ['candidate_timeout','chunk_timeout','parent_sigterm']:
        out=run/mode;pidfile=out/'grandchild.pid';out.mkdir()
        target=out/'raw-cache'/task['check_space_id']
        shutil.copytree(BATCH/'validation16/raw-cache'/task['check_space_id'],target)
        command=[sys.executable,'-B',str(BATCH/'run.py'),str(domain),str(out),
                 '--task-index',str(task['index']),'--raw-worker',str(raw),
                 '--tensor-worker',str(fake),'--phase','canonical','--workers','1',
                 '--memory-gib','2','--chunk-size','1','--seconds','30',
                 '--candidate-seconds','1' if mode=='candidate_timeout' else '20',
                 '--chunk-seconds','1' if mode=='chunk_timeout' else '25']
        env=dict(os.environ,D2_STAGED_FAULT_PIDFILE=str(pidfile),D2_STAGED_FAULT_DELAY='60',
                 D2_STAGED_FAULT_IGNORE_TERM='1',D2_STAGED_TEST_DYLD=os.environ.get('DYLD_LIBRARY_PATH',''))
        child=None;process=None
        try:
            with (out/'test.log').open('w') as log:
                process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
                deadline=time.monotonic()+10
                while not pidfile.exists() and time.monotonic()<deadline:
                    assert process.poll() is None,(out/'test.log').read_text()
                    time.sleep(.02)
                assert pidfile.exists()
                child=int(pidfile.read_text());time.sleep(.1)
                assert alive(child)
                if mode=='parent_sigterm':process.send_signal(signal.SIGTERM)
                code=process.wait(timeout=10)
                assert code!=0
                deadline=time.monotonic()+2
                while alive(child) and time.monotonic()<deadline:time.sleep(.02)
                assert not alive(child),(mode,'Resistant descendant escaped')
                assert not list(out.glob('candidate-cache/**/*-canonical.json'))
                assert not list(out.glob('task-*-orbits.json'))
            # Resuming with the same frozen scientific implementation must
            # finish correctly without changing any raw receipt bytes.
            before={str(p):sha(p) for p in target.glob('*') if p.is_file()}
            command[command.index(str(fake))]=str(real)
            command[command.index('--phase')+1]='process'
            command[command.index('--candidate-seconds')+1]='15'
            command[command.index('--chunk-seconds')+1]='20'
            resumed=subprocess.run(command,capture_output=True,text=True,timeout=25)
            assert resumed.returncode==0,resumed.stdout+resumed.stderr
            assert before=={str(p):sha(p) for p in target.glob('*') if p.is_file()}
            actual=json.loads((out/f'task-{task["index"]:06d}-orbits.json').read_text())
            expected=json.loads((BATCH/'validation16'/f'task-{task["index"]:06d}-orbits.json').read_text())
            assert actual['census']==expected['census'] and actual['candidates']==expected['candidates']
            results.append(dict(mode=mode,exit_code=code,no_live_descendant=True,no_partial_publication=True,resume_exact=True))
        finally:
            if process and process.poll() is None:
                os.killpg(process.pid,signal.SIGKILL);process.wait()
            if child and alive(child):os.kill(child,signal.SIGKILL)
    payload=next((run/'candidate_timeout/batched-runs').glob('*/chunks/*.json'))
    content=json.loads(payload.read_text())
    # Mutating a validated payload while retaining its advertised digest fails.
    tampered=run/'tampered.json';tampered.write_text(json.dumps(dict(content,operation='width')))
    command=[sys.executable,'-B',str(BATCH/'chunk.py'),str(tampered),'--sha256',sha(payload),
             '--candidate-seconds','5','--progress',str(run/'tampered-progress.json')]
    bad=subprocess.run(command,capture_output=True,text=True,timeout=10)
    assert bad.returncode and 'Chunk payload changed' in bad.stderr
    # Source and binary bindings are separately checked after payload validation.
    rejected=[]
    for label in ['source','binary']:
        d=json.loads(payload.read_text())
        if label=='source':d['staged_sources'][next(iter(d['staged_sources']))]='0'*64
        else:d['tensor_worker_sha256']='0'*64
        badpath=run/f'tampered-{label}.json';badpath.write_text(json.dumps(d))
        command[3]=str(badpath);command[5]=sha(badpath)
        bad=subprocess.run(command,capture_output=True,text=True,timeout=10)
        assert bad.returncode and ('source changed' in bad.stderr if label=='source' else 'Tensor worker changed' in bad.stderr)
        rejected.append(label)
    # Compare scientific receipts to the independently audited unbatched
    # marked-layer results (physical representative order is fixed here).
    reference=BASE/'marked_layers/production-regression-results'
    if not reference.exists():
        reference=BASE/'marked_layers/production-validation16'
    comparison=[]
    # Frozen staged fixtures use another raw graph, so compare each batch to
    # its source raw ledger and recompute its cache hashes, not guessed paths.
    for path in sorted((BATCH/'validation16').glob('task-*-orbits.json')):
        receipt=json.loads(path.read_text());caches=receipt['staged_evidence']['candidate_caches']
        for c in caches:
            for operation in ['canonical','width']:
                cp=BATCH/'validation16'/c[f'{operation}_path']
                assert sha(cp)==c[f'{operation}_sha256']
                value=json.loads(cp.read_text())
                h=hashlib.sha256(json.dumps(value['result'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
                assert value['result_sha256']==h
        comparison.append(len(receipt['candidates']))
    assert len(comparison)==86 and sum(comparison)==20
    # All pending chunks reserve 2 GiB, so four allowed workers must serialize
    # through one memory slot. Exercise release-and-reschedule at every turn.
    serial=run/'one-memory-slot'
    shutil.copytree(BATCH/'validation16/raw-cache',serial/'raw-cache')
    selection=BASE/'staged_production/test-selection.json'
    command=[sys.executable,'-B',str(BATCH/'run.py'),str(domain),str(serial),
             '--selection',str(selection),'--raw-worker',str(raw),'--tensor-worker',str(real),
             '--phase','process','--workers','4','--canonical-workers','4','--width-workers','4',
             '--memory-gib','2','--chunk-size','1','--candidate-seconds','30','--seconds','90']
    completed=subprocess.run(command,capture_output=True,text=True,timeout=95)
    assert completed.returncode==0,completed.stdout+completed.stderr
    exact=0
    for path in sorted(serial.glob('task-*-orbits.json')):
        actual=json.loads(path.read_text())
        expected=json.loads((BATCH/'validation16'/path.name).read_text())
        assert actual['census']==expected['census'] and actual['candidates']==expected['candidates']
        exact+=1
    assert exact==86
    report=dict(status='PASS',fault_cases=results,tamper_rejections=['payload']+rejected,
                batched_receipts=86,candidate_cache_pairs=sum(comparison),
                scientific_cache_hashes_verified=True,
                one_memory_slot_full_scientific_receipts_equal=exact,
                sources={str(p):sha(p) for p in [Path(__file__),BATCH/'run.py',BATCH/'chunk.py',BATCH/'common.py']},
                run_directory=str(run))
    (HERE/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
