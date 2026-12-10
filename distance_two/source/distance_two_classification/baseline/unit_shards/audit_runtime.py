"""Exercise shard deadline/signal cleanup and provenance rejection independently."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent


def live(pid):
    result=subprocess.run(['ps','-o','stat=','-p',str(pid)],text=True,capture_output=True)
    return bool(result.stdout.strip()) and not result.stdout.strip().startswith('Z')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Refusing existing audit')
    work=Path(tempfile.mkdtemp(prefix='runtime-',dir=HERE))
    worker=work/'stall-worker'
    worker.write_text('#!'+sys.executable+'\n'+'''import os,pathlib,signal,subprocess,sys,time
pathlib.Path(os.environ['TEST_NATIVE_PID']).write_text(str(os.getpid()))
child=subprocess.Popen([sys.executable,'-c',"import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(300)"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
pathlib.Path(os.environ['TEST_GRAND_PID']).write_text(str(child.pid))
signal.signal(signal.SIGTERM,signal.SIG_IGN)
time.sleep(300)
''');worker.chmod(0o700)
    records=[]
    for mode in ('deadline','sigterm'):
        out=work/(mode+'.jsonl');native_pid=work/(mode+'-native.pid');grand_pid=work/(mode+'-grand.pid')
        code='import sys;from pathlib import Path;sys.path.insert(0,'+repr(str(HERE))+');import driver;driver.native(Path('+repr(str(worker))+'),[],Path('+repr(str(out))+'),lines=("x"*1000000 for _ in range(2)),seconds='+('1'if mode=='deadline'else'300')+')'
        env=dict(os.environ,TEST_NATIVE_PID=str(native_pid),TEST_GRAND_PID=str(grand_pid))
        started=time.monotonic();run=subprocess.Popen([sys.executable,'-B','-c',code],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env,start_new_session=True)
        pids=[]
        try:
            limit=time.monotonic()+5
            while not (native_pid.exists()and grand_pid.exists()):
                if time.monotonic()>limit:raise AssertionError('Native did not start')
                time.sleep(.02)
            pids=[int(native_pid.read_text()),int(grand_pid.read_text())]
            if mode=='sigterm':time.sleep(.1);os.kill(run.pid,signal.SIGTERM)
            stdout,stderr=run.communicate(timeout=5)
            elapsed=time.monotonic()-started
            time.sleep(.05)
            assert all(not live(pid)for pid in pids),(mode,pids)
            assert not out.exists() and not out.with_suffix('.receipt.json').exists()
            assert run.returncode!=0 and elapsed<4
            if mode=='sigterm':assert run.returncode==143,run.returncode
            records.append(dict(mode=mode,status='PASS',elapsed_seconds=elapsed,exit_code=run.returncode,descendants_gone=True))
        finally:
            if run.poll()is None:os.killpg(run.pid,signal.SIGKILL);run.wait()
            for pid in pids:
                try:os.kill(pid,signal.SIGKILL)
                except ProcessLookupError:pass
    import driver
    import shutil
    original=HERE/'validation-v2/n8-q3';case=work/'binding';case.mkdir()
    for name in ('parent.jsonl','parent.receipt.json','on-single.jsonl','on-single.receipt.json','on-shard0.jsonl','on-shard0.receipt.json'):
        shutil.copy2(original/name,case/name)
    parent=case/'parent.jsonl';single=case/'on-single.jsonl';parent_receipt=case/'parent.receipt.json';single_receipt=case/'on-single.receipt.json'
    def rejected(label,shards):
        try:driver.merge(parent,shards,case/(label+'.jsonl'))
        except (AssertionError,ValueError):records.append(dict(mode=label,status='PASS'));return
        raise AssertionError('Invalid coverage/provenance accepted: '+label)
    rejected('overlap',[single,single]);rejected('gap',[case/'on-shard0.jsonl'])
    old=single_receipt.read_bytes();bad=json.loads(old);bad['parent_receipt_sha256']='0'*64;single_receipt.write_text(json.dumps(bad));rejected('changed-parent-receipt',[single]);single_receipt.write_bytes(old)
    old=parent_receipt.read_bytes();bad=json.loads(old);bad['header']['n']+=1;parent_receipt.write_text(json.dumps(bad));rejected('mismatched-parent-header',[single]);parent_receipt.write_bytes(old)
    result=dict(status='PASS',cases=records,work_directory=str(work),
                driver_sha256=hashlib.sha256((HERE/'driver.py').read_bytes()).hexdigest(),verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
