"""Kill a real staged pipeline mid-candidate, then verify exact cached resume."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'baseline'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def alive(pid):
    p=subprocess.run(['ps','-p',str(pid),'-o','stat='],text=True,capture_output=True)
    return p.returncode==0 and bool(p.stdout.strip()) and not p.stdout.strip().startswith('Z')


def main():
    run=HERE/f'preemption-run-{time.time_ns()}'
    run.mkdir()
    domain=BASE/'staged-regression-domain.json';data=json.loads(domain.read_text())
    task=next(t for t in data['tasks'] if t['n']==8 and t['k']==3)
    selection=run/'selection.json'
    selection.write_text(json.dumps(dict(manifest_sha256=digest(domain),selected_count=1,task_indices=[task['index']]))+'\n')
    output=run/'results';pidfile=run/'grandchild.pid'
    command=[sys.executable,str(BASE/'staged_production/pipeline.py'),str(domain),str(output),
             '--selection',str(selection),'--raw-worker',str(BASE/'raw-prefix-worker-q13'),
             '--tensor-worker',str(HERE/'delayed_tensor_worker.py'),'--raw-workers','1',
             '--canonical-workers','1','--width-workers','1','--memory-gib','2',
             '--raw-seconds','30','--candidate-seconds','60','--phase','all']
    environment=dict(os.environ,D2_STAGED_FAULT_PIDFILE=str(pidfile),D2_STAGED_FAULT_DELAY='30',
                     D2_STAGED_TEST_DYLD=os.environ.get('DYLD_LIBRARY_PATH',''),
                     D2_STAGED_FAULT_IGNORE_TERM='1')
    child_pid=None;process=None
    try:
        with (run/'interrupted.log').open('w') as log:
            process=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,env=environment,start_new_session=True)
            deadline=time.monotonic()+20
            widths=[]
            while time.monotonic()<deadline:
                widths=list(output.glob('candidate-cache/**/candidate-*-width.json'))
                if pidfile.exists() and widths:break
                assert process.poll() is None,'Pipeline exited before fault injection'
                time.sleep(0.02)
            assert pidfile.exists() and len(widths)==1
            child_pid=int(pidfile.read_text())
            assert alive(child_pid)
            time.sleep(0.1)  # Let the fault child install its SIGTERM handler.
            assert not list(output.glob('candidate-cache/**/candidate-*-canonical.json'))
            completed_task=output/f'task-{task["index"]:06d}-orbits.json'
            assert not completed_task.exists()
            raw_levels=list(output.glob('raw-cache/**/*.receipt.json'))
            assert len(raw_levels)==3
            protected=[*raw_levels,*widths]
            before={str(p):dict(sha256=digest(p),mtime_ns=p.stat().st_mtime_ns) for p in protected}
            # Signal the pipeline alone. Its separately sessioned candidate
            # and the extra grandchild must still be terminated by forwarding.
            process.send_signal(signal.SIGTERM)
            code=process.wait(timeout=10)
            assert code!=0
            deadline=time.monotonic()+2
            while alive(child_pid) and time.monotonic()<deadline:time.sleep(0.02)
            assert not alive(child_pid),'Tensor grandchild escaped pipeline termination'
            assert not completed_task.exists()
        environment['D2_STAGED_FAULT_DELAY']='0.01'
        with (run/'resumed.log').open('w') as log:
            resumed=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=environment,timeout=30)
        assert resumed.returncode==0,(run/'resumed.log').read_text()
        for p in protected:
            assert dict(sha256=digest(p),mtime_ns=p.stat().st_mtime_ns)==before[str(p)]
        actual=json.loads(completed_task.read_text())
        expected=json.loads((BASE/'staged-reference-receipts'/completed_task.name).read_text())
        assert actual['census']==expected['census'] and actual['candidates']==expected['candidates']
        record=dict(status='PASS',pipeline_exit_on_sigterm=code,
                    grandchild_ignores_sigterm=True,
                    escaped_grandchild=False,partial_task_published=False,
                    cached_raw_levels_reused=3,cached_widths_reused=1,
                    resumed_scientific_receipt_exact=True,run_directory=str(run),
                    adapter_sha256={p.name:digest(p) for p in (BASE/'staged_production').glob('*.py')},
                    test_sha256=digest(Path(__file__)))
        (HERE/'preemption-test.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps(record))
    finally:
        if process is not None and process.poll() is None:
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            process.wait()
        if child_pid is not None and alive(child_pid):
            try:os.kill(child_pid,signal.SIGKILL)
            except ProcessLookupError:pass


if __name__=='__main__':main()
