"""Run an unchanged frozen merge on private local disk; publish its proof last."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def stop_child(process):
    if process.poll() is not None:return
    try:os.killpg(process.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    # The frozen child owns separate native process groups and needs time to
    # run its own reviewed0.2s cleanup before the outer process is killed.
    try:process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        process.wait()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--continuation',type=Path,required=True)
    p.add_argument('--continuation-sha256',required=True)
    p.add_argument('--local-root',type=Path,default=Path(os.environ.get('SLURM_TMPDIR','/tmp')))
    p.add_argument('--maximum-local-gib',type=int,default=120)
    p.add_argument('arguments',nargs=argparse.REMAINDER);a=p.parse_args()
    args=a.arguments[1:]if a.arguments[:1]==['--']else a.arguments
    if sha(a.continuation)!=a.continuation_sha256:raise ValueError('Wrong frozen continuation')
    if len(args)<4 or args[0]!='merge':raise ValueError('Pass the frozen merge arguments after --')
    n,k=int(args[1]),int(args[2]);campaign=Path(args[3]).resolve()
    if not campaign.is_dir()or a.maximum_local_gib<1:raise ValueError('Missing campaign/local budget')
    lock=(campaign/f'q{k:02}.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    prefix=f'q{k:02}';proof_path=campaign/(prefix+'-ledger.proof.json')
    if proof_path.exists():
        proof=json.loads(proof_path.read_bytes())
        if(proof['schema'],proof['n'],proof['k'])!=('d2-projective-descent-complete-v1',n,k):raise ValueError('Wrong completed task domain')
        for filename,field in[(prefix+'-ledger.jsonl','ledger_sha256'),(prefix+'-raw.jsonl','raw_sha256')]:
            if sha(campaign/filename)!=proof[field]:raise ValueError('Changed completed materialization')
        if sha(campaign/(prefix+'-dedup.sqlite'))!=proof['execution_provenance']['sqlite_sha256']:raise ValueError('Changed completed SQLite evidence')
        print('Existing complete materialization verified');return
    producer_bytes=sum(x.stat().st_size for x in(campaign/(prefix+'-parts')).glob('*.jsonl'))
    # A conservative five-times-output allowance covers the unique database,
    # primary-key index, ledger, raw records and temporary publication copies.
    required=5*producer_bytes+(1<<30)
    budget=a.maximum_local_gib*(1<<30)
    free=shutil.disk_usage(a.local_root).free
    if required>budget or required>free*3//4:
        raise ValueError(f'Local disk budget is insufficient: need{required}, budget{budget}, free{free}')
    temporary=Path(tempfile.mkdtemp(prefix='distance-two-projective-'+prefix+'-',dir=a.local_root))
    temporary.chmod(0o700);copying=[];process=None;stopping=threading.Event()
    def interrupt(signum,frame):stopping.set()
    signal.signal(signal.SIGTERM,interrupt);signal.signal(signal.SIGINT,interrupt)
    before=None;start=time.monotonic()
    try:
        for entry in campaign.iterdir():
            if entry.name.endswith('-parts')or(entry.name.startswith('q')and not entry.name.startswith(prefix+'-')and(entry.name.endswith('.json')or entry.name.endswith('.jsonl'))):
                (temporary/entry.name).symlink_to(entry)
        database=campaign/(prefix+'-dedup.sqlite')
        if database.exists():
            # Recover any hot rollback journal after the former allocation
            # stopped, then copy a closed, consistent derived checkpoint.
            connection=sqlite3.connect(database,timeout=30)
            if connection.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('Damaged scratch checkpoint')
            connection.close();before=sha(database)
            shutil.copyfile(database,temporary/database.name)
            if sha(temporary/database.name)!=before:raise ValueError('Checkpoint copy changed')
        command=args.copy();command[3]=str(temporary)
        command[command.index('--parent')+1]=str(temporary/f'q{k+1:02}-ledger.jsonl')
        process=subprocess.Popen([sys.executable,'-B',str(a.continuation.resolve()),*command],start_new_session=True)
        while process.poll()is None:
            if stopping.wait(0.1):stop_child(process);raise InterruptedError('Local merge interrupted; scratch checkpoint preserved')
        if process.returncode:raise RuntimeError(f'Frozen continuation exited{process.returncode}')
        if stopping.is_set():raise InterruptedError('Local merge stopped before publication')
        local_proof=temporary/proof_path.name;proof=json.loads(local_proof.read_bytes())
        expected={prefix+'-dedup.sqlite':proof['execution_provenance']['sqlite_sha256'],
                  prefix+'-ledger.jsonl':proof['ledger_sha256'],prefix+'-raw.jsonl':proof['raw_sha256']}
        for name,digest in expected.items():
            if sha(temporary/name)!=digest:raise ValueError('Frozen output differs from proof')
        # Prepare complete copies before changing any published data. A stop
        # during copying retains the old shared checkpoint and no final proof.
        for name,digest in expected.items():
            if stopping.is_set():raise InterruptedError('Stopped during publication preparation')
            target=campaign/name;staged=target.with_name(target.name+'.copying-'+str(os.getpid()));copying.append(staged)
            shutil.copyfile(temporary/name,staged)
            if sha(staged)!=digest:raise ValueError('Publication copy differs')
        if stopping.is_set():raise InterruptedError('Stopped before commit')
        for staged,name in zip(copying,expected,strict=True):
            target=campaign/name
            if target.exists()and name!=prefix+'-dedup.sqlite'and sha(target)!=expected[name]:raise ValueError('Existing immutable artifact differs')
            staged.replace(target)
        receipt=dict(schema='d2-projective-local-materialization-v1',n=n,k=k,wrapper_sha256=sha(Path(__file__).resolve()),
            continuation_sha256=sha(a.continuation),previous_checkpoint_sha256=before,
            required_local_bytes_upper_bound=required,local_budget_bytes=budget,source_chunk_bytes=producer_bytes,
            proof_sha256=sha(local_proof),published=expected,elapsed_seconds=time.monotonic()-start,
            slurm_job_id=os.environ.get('SLURM_JOB_ID'))
        receipt_path=campaign/(prefix+'-local-materialization.json');data=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
        with tempfile.NamedTemporaryFile(dir=campaign,delete=False)as out:out.write(data);staged=Path(out.name)
        staged.replace(receipt_path)
        # Proof publication is the final scientific commit point.
        with tempfile.NamedTemporaryFile(dir=campaign,delete=False)as out:out.write(local_proof.read_bytes());staged=Path(out.name)
        staged.replace(proof_path)
        print(json.dumps(receipt),flush=True)
    finally:
        if process is not None:stop_child(process)
        for staged in copying:
            if staged.exists():staged.unlink()
        shutil.rmtree(temporary)


if __name__=='__main__':main()
