"""Bounded early tar harvest of sealed partition batches, with exact local resume.

A complete destination is published only after every registered part is locally
verified. Original scientific collectors and their completeness rules are unchanged.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
TAR_SHA = 'feb72c99308fe7f77a8a81ff2106ea7300c3b07a31489b06ac039bd71fed3230'
TAR_PATH = HERE/'fetch_partition_tar.py'
SCHEMA = 'd2-q10-checkpointed-tar-harvest-v1'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def read(path):
    return json.loads(path.read_bytes())


need(sha(TAR_PATH) == TAR_SHA, 'Frozen tar transport changed')
spec = importlib.util.spec_from_file_location('d2_frozen_tar', TAR_PATH)
tar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tar)


def immutable(path, value):
    body = packed(value)
    if path.exists():
        need(path.is_file() and not path.is_symlink() and path.read_bytes() == body,
             'Conflicting immutable checkpoint: '+str(path))
        return
    tmp = path.with_name('.'+path.name+'.'+str(os.getpid())+'.writing')
    with tmp.open('xb') as f:
        f.write(body)
    try:
        os.link(tmp, path)
    finally:
        tmp.unlink()


# A probe examines only completed-part seals, not live native data or the scheduler.
# The frozen tar transport subsequently authenticates every declared sealed byte.
GATE_CODE = r'''
import hashlib,json,pathlib,stat,sys
root=pathlib.Path(sys.argv[1]);authority=json.loads(sys.argv[2]);ready={}
if root.is_symlink():raise ValueError('Symlink remote root')
for idx in authority['parts']:
 part=root/('part-%05d'%idx);path=part/'complete.json'
 if not path.exists():continue
 if part.is_symlink()or not part.is_dir()or not stat.S_ISREG(path.lstat().st_mode):raise ValueError('Nonregular completion seal')
 body=path.read_bytes();r=json.loads(body)
 if r['part']!=idx or r['plan_sha256']!=authority['plan_sha256']or r['partition_sha256']!=authority['partition_sha256']or r['target_sha256']!=authority['target_sha256']or type(r['parents'])is not int or r['parents']<=0:raise ValueError('Wrong completed part authority')
 for key in('search_sha256','physical_sha256'):
  if len(r[key])!=64 or any(c not in '0123456789abcdef'for c in r[key]):raise ValueError('Invalid completion digest')
 ready[str(idx)]=hashlib.sha256(body).hexdigest()
print(json.dumps(ready,sort_keys=True))
'''


class Children:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = set()
        self.stopping = threading.Event()

    def stop(self, process):
        with process.harvest_cleanup_lock:
            if process.harvest_cleaned:
                return
            self._stop(process)
            process.harvest_cleaned = True

    def _stop(self, process):
        # The tar child handles TERM and kills its separately sessioned SSH child.
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError:
            if process.poll() is None:
                raise
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            if process.poll() is None:
                raise
        process.wait()

    def call(self, command, seconds):
        need(seconds > 0 and not self.stopping.is_set(), 'Harvest stopped/deadline')
        with self.lock:
            need(not self.stopping.is_set(), 'Harvest stopped')
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, start_new_session=True)
            process.harvest_cleanup_lock = threading.Lock()
            process.harvest_cleaned = False
            self.active.add(process)
        try:
            out, err = process.communicate(timeout=seconds)
            need(process.returncode == 0, 'Harvest child failed: '+err.decode(errors='replace')[-3000:])
            return out
        finally:
            self.stop(process)
            with self.lock:
                self.active.discard(process)

    def close(self):
        self.stopping.set()
        with self.lock:
            active = list(self.active)
        for process in active:
            self.stop(process)


def verify_batch(folder, identity):
    request = read(folder/'request.json')
    need(request['identity_sha256'] == hashlib.sha256(packed(identity)).hexdigest(), 'Batch identity differs')
    parts = request['parts']
    need(parts == sorted(set(parts)) and parts and set(parts) <= set(identity['parts']), 'Invalid batch domain')
    need(set(request['seal_sha256']) == {str(i) for i in parts}, 'Incomplete gate pins')
    authority = dict(registration_sha256=identity['registration_sha256'], plan_sha256=identity['plan_sha256'],
                     partition_sha256=identity['partition_sha256'], parts=parts)
    target = folder/'files'
    receipt = read(target/'transport-receipt.json')
    need(receipt['schema'] == tar.SCHEMA and receipt['status'] == 'PASS'
         and receipt['source_sha256'] == TAR_SHA and receipt['authority'] == authority,
         'Unknown batch transport/source authority')
    manifest = tar.inspect(target, authority)
    need(receipt['files'] == manifest['files'] and receipt['seals'] == manifest['seals'] == request['seal_sha256']
         and receipt['manifest_sha256'] == hashlib.sha256(packed(manifest)).hexdigest()
         and receipt['payload_bytes'] == sum(v['bytes'] for v in manifest['files'].values()),
         'Transport checkpoint differs from original sealed files')
    proof = dict(schema=SCHEMA, status='PASS', identity_sha256=request['identity_sha256'], parts=parts,
                 request_sha256=sha(folder/'request.json'), transport_receipt_sha256=sha(target/'transport-receipt.json'),
                 file_count=len(manifest['files']), payload_bytes=receipt['payload_bytes'])
    immutable(folder/'verified.json', proof)
    return proof, receipt


class Job:
    def __init__(self, registration, registration_pin, destination, local_root):
        need(sha(registration) == registration_pin, 'Registration pin changed')
        self.registration, self.pin = registration.resolve(), registration_pin
        self.record = read(registration)
        record = self.record
        self.plan_path = D2/'staging'/record['source']/'plan.json'
        need(sha(self.plan_path) == record['plan_sha256'], 'Staged plan changed')
        plan = read(self.plan_path)
        need(plan['partition_sha256'] == record['partition_sha256'] and
             sorted(i for lane in plan['lanes'] for i in lane) == sorted(record['parts']) and
             len(record['parts']) == len(set(record['parts'])), 'Registered source domain differs')
        self.destination, self.local_root = destination, local_root
        self.work = destination.with_name(destination.name+'.harvest')
        self.work.mkdir(parents=True, exist_ok=True)
        self.lock = (self.work/'lock').open('a')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.identity = dict(schema=SCHEMA, registration_sha256=registration_pin,
                             plan_sha256=record['plan_sha256'], partition_sha256=record['partition_sha256'],
                             parts=sorted(record['parts']), site=record['site'], target_sha256=plan['files']['targets.bin'],
                             source_sha256=sha(Path(__file__)), tar_source_sha256=TAR_SHA)
        immutable(self.work/'identity.json', self.identity)
        self.covered, self.busy, self.ready, self.batches = set(), set(), {}, []
        self.probes, self.launched, self.reused = 0, 0, 0
        for folder in sorted(self.work.glob('batch-*')):
            if not (folder/'files/transport-receipt.json').exists():
                continue
            proof, _ = verify_batch(folder, self.identity)
            need(not self.covered.intersection(proof['parts']), 'Overlapping immutable batches')
            self.covered.update(proof['parts']); self.batches.append(folder); self.reused += 1
        self.done = False
        if self.destination.exists():
            self.verify_complete()
            self.done = True

    def authority(self, parts):
        return {k:self.identity[k] for k in ('plan_sha256','partition_sha256','target_sha256')} | {'parts':parts}

    def probe(self, children, seconds):
        missing = sorted(set(self.identity['parts'])-self.covered-self.busy-set(map(int,self.ready)))
        if not missing:
            return
        if self.local_root is not None:
            command = [sys.executable, '-B', '-c', GATE_CODE, str(self.local_root), packed(self.authority(missing)).decode()]
        else:
            site = self.record['site']; need(site in ('engaging','perlmutter'), 'Unknown site')
            user, host, py = ('a_wills','orcd-login.mit.edu','/home/a_wills/distance_two_classification/env/bin/python') if site=='engaging' else ('adam','perlmutter.nersc.gov','/global/homes/a/adam/distance_two_classification/env/bin/python')
            command = ['ssh','-S',str(Path.home()/'.ssh'/f'{site}-{user}.sock'),'-o','BatchMode=yes','-o','ProxyCommand=false','-o','ConnectTimeout=20',f'{user}@{host}',shlex.join([py,'-B','-c',GATE_CODE,self.record['remote_output'],packed(self.authority(missing)).decode()])]
        got = json.loads(children.call(command, seconds)); self.probes += 1
        need(set(map(int,got)) <= set(missing), 'Probe returned foreign parts')
        self.ready.update(got)

    def launch(self, count, children, seconds):
        selected = sorted(map(int,self.ready))[:count]
        request = dict(identity_sha256=sha(self.work/'identity.json'), parts=selected,
                       seal_sha256={str(i):self.ready[str(i)] for i in selected})
        folder = self.work/('batch-'+hashlib.sha256(packed(request)).hexdigest()[:24])
        folder.mkdir(exist_ok=True)
        immutable(folder/'request.json',request)
        for i in selected:self.ready.pop(str(i))
        self.busy.update(selected); self.launched += 1
        command=[sys.executable,'-B',str(TAR_PATH),'fetch',str(self.registration),str(folder/'files'),
                 '--registration-sha256',self.pin,'--parts',','.join(map(str,selected)),
                 '--seconds',str(max(1,seconds-5))]
        if self.local_root is not None:command+=['--local-root',str(self.local_root)]
        def execute():
            if not (folder/'files').exists():
                children.call(command, seconds)
            proof,_ = verify_batch(folder,self.identity)
            return folder, proof
        return selected, execute

    def commit(self, selected, result):
        folder, proof = result
        need(proof['parts'] == selected and not self.covered.intersection(selected), 'Batch overlap/returned scope differs')
        self.busy.difference_update(selected); self.covered.update(selected); self.batches.append(folder)
        print(json.dumps(dict(event='batch_verified',source=self.record['source'],parts=selected,
                              covered=len(self.covered),registered=len(self.identity['parts']))),flush=True)

    def completion(self):
        batches=[]; files=size=0
        for folder in sorted(self.batches):
            proof,_=verify_batch(folder,self.identity)
            batches.append(dict(directory=folder.name,verified_sha256=sha(folder/'verified.json'),
                                transport_receipt_sha256=proof['transport_receipt_sha256'],parts=proof['parts']))
            files+=proof['file_count'];size+=proof['payload_bytes']
        return dict(schema=SCHEMA,status='PASS',complete_registered_job=True,identity_sha256=sha(self.work/'identity.json'),
                    registration_sha256=self.pin,plan_sha256=self.identity['plan_sha256'],
                    partition_sha256=self.identity['partition_sha256'],parts=self.identity['parts'],batches=batches,
                    file_count=files,payload_bytes=size,source_sha256=self.identity['source_sha256'],tar_source_sha256=TAR_SHA,
                    scope='Every registered part is locally seal-verified. Scientific restriction collection and global partition coverage remain separate.')

    def verify_complete(self):
        need(self.covered == set(self.identity['parts']), 'Published destination lacks a complete checkpoint chain')
        expected=self.completion()
        need(read(self.destination/'harvest-complete.json')==expected,'Completed harvest authority differs')
        for folder in self.batches:
            receipt=read(folder/'files/transport-receipt.json')
            manifest=tar.inspect(self.destination,receipt['authority'])
            need(manifest['files']==receipt['files'] and manifest['seals']==receipt['seals'], 'Completed destination bytes changed')

    def assemble(self):
        need(self.covered == set(self.identity['parts']) and not self.busy, 'Premature completed destination')
        stage=self.work/'assembled';stage.mkdir(exist_ok=True)
        for folder in sorted(self.batches):
            _,receipt=verify_batch(folder,self.identity)
            for name,pin in receipt['files'].items():
                source=tar.regular(folder/'files',name);target=stage/name;target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists():
                    need(tar.sha(tar.regular(stage,name))==pin['sha256'],'Changed assembly checkpoint')
                else:
                    try:os.link(source,target)
                    except OSError as exc:
                        import errno
                        if exc.errno!=errno.EXDEV:raise
                        shutil.copyfile(source,target)
                need(target.stat().st_size==pin['bytes'],'Assembly size differs')
            manifest=tar.inspect(stage,receipt['authority'])
            need(manifest['files']==receipt['files'] and manifest['seals']==receipt['seals'],'Assembled bytes differ')
        immutable(stage/'harvest-complete.json',self.completion())
        need(not self.destination.exists(),'Destination appeared during harvest')
        stage.rename(self.destination);self.done=True
        return self.destination


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('registrations',nargs='+',type=Path)
    p.add_argument('--registration-sha256',nargs='+',required=True)
    p.add_argument('--destination-root',type=Path,default=D2/'results')
    p.add_argument('--destination',type=Path,help='Single-registration explicit NEW destination')
    p.add_argument('--local-root',type=Path,help='Single-registration local control, with no remote access')
    p.add_argument('--watch',action='store_true');p.add_argument('--workers',type=int,default=2)
    p.add_argument('--batch-parts',type=int,default=4);p.add_argument('--poll-seconds',type=float,default=60)
    p.add_argument('--seconds',type=float,default=36000);p.add_argument('--batch-seconds',type=float,default=600)
    p.add_argument('--maximum-new-batches',type=int,help='Finite checkpoint-only control; never asserts completion')
    a=p.parse_args();need(len(a.registrations)==len(a.registration_sha256),'Every registration needs an external pin')
    need(len(a.registrations)<=8 and (len(a.registrations)==1 or not(a.destination or a.local_root)), 'Ambiguous destination/local control')
    need(1<=a.workers<=4 and 1<=a.batch_parts<=16 and a.poll_seconds>=1 and a.seconds>0 and a.batch_seconds>5,'Invalid bounded harvest resources')
    if a.maximum_new_batches is not None:need(a.maximum_new_batches>0,'Bad finite checkpoint batch count')
    jobs=[]
    for path,pin in zip(a.registrations,a.registration_sha256,strict=True):
        record=read(path);destination=a.destination or a.destination_root/record['site']/record['source']
        jobs.append(Job(path,pin,destination,a.local_root))
    need(len({j.destination.resolve()for j in jobs})==len(jobs),'Repeated destination')
    children=Children();deadline=time.monotonic()+a.seconds;pending={};next_probe={j:0 for j in jobs};launched=0
    def interrupted(*_):raise InterruptedError('Harvest interrupted; committed batches remain reusable')
    for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupted)
    pool=ThreadPoolExecutor(max_workers=a.workers)
    try:
        while not all(j.done for j in jobs):
            need(time.monotonic()<deadline,'Finite harvest deadline; resume existing checkpoints')
            for future in list(pending):
                if future.done():
                    job,selected=pending.pop(future);job.commit(selected,future.result())
            for job in jobs:
                if not job.done and job.covered==set(job.identity['parts']) and not job.busy:
                    job.assemble()
            if all(j.done for j in jobs):break
            limit=a.maximum_new_batches is not None and launched>=a.maximum_new_batches
            if limit and not pending:break
            for job in jobs:
                if not job.done and not limit and time.monotonic()>=next_probe[job]:
                    job.probe(children,min(120,deadline-time.monotonic()));next_probe[job]=time.monotonic()+a.poll_seconds
            while len(pending)<a.workers and not(a.maximum_new_batches is not None and launched>=a.maximum_new_batches):
                eligible=[j for j in jobs if j.ready and not j.done]
                if not eligible:break
                job=min(eligible,key=lambda j:(len(j.busy),j.launched));selected,execute=job.launch(a.batch_parts,children,min(a.batch_seconds,deadline-time.monotonic()))
                pending[pool.submit(execute)]=(job,selected);launched+=1
            if pending:
                wait(pending,timeout=min(1,max(.01,deadline-time.monotonic())),return_when=FIRST_COMPLETED)
            elif not a.watch:
                break
            else:
                time.sleep(min(1,max(.01,deadline-time.monotonic())))
        result=dict(schema=SCHEMA,status='PASS',complete_registered_jobs=all(j.done for j in jobs),
                    jobs=[dict(registration_sha256=j.pin,destination=str(j.destination),covered=len(j.covered),
                               registered=len(j.identity['parts']),complete=j.done,probes=j.probes,new_batches=j.launched,reused_batches=j.reused,
                               completion_sha256=sha(j.destination/'harvest-complete.json')if j.done else None)for j in jobs])
        print(json.dumps(result),flush=True)
        if not result['complete_registered_jobs'] and a.maximum_new_batches is None:
            raise SystemExit('Registered jobs are not yet complete; resume with --watch')
    finally:
        for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,signal.SIG_IGN)
        children.close();pool.shutdown(wait=True,cancel_futures=True)
        for job in jobs:job.lock.close()


if __name__=='__main__':main()
