"""Finite Linux controls for the portable farm; never a classification receipt."""
import argparse,hashlib,json,os,shutil,signal,subprocess,sys,time
from pathlib import Path

def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(p):return json.loads(p.read_bytes())
def put(p,v):p.write_bytes(packed(v))
def dead(pid):
    try:
        return Path('/proc/%d/stat'%pid).read_text().split()[2]=='Z'
    except FileNotFoundError:return True

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=Path);p.add_argument('manifest_sha256');p.add_argument('output',type=Path);a=p.parse_args()
    assert sys.platform.startswith('linux')and sha(a.package/'manifest.json')==a.manifest_sha256
    a.output.mkdir(parents=True,exist_ok=False);original=read(a.package/'queries.json');assert original['purpose']=='known-output-resource-benchmark'
    def fixture(name,change=None,fake=None):
        dest=a.output/name;shutil.copytree(a.package,dest);q=read(dest/'queries.json');q['purpose']='fresh-positive-fallback-maps';q['queries']=q['queries'][:2 if fake is None else 1]
        if change:change(q)
        put(dest/'queries.json',q)
        if fake is not None:
            (dest/'tensor-worker-length31').write_text(fake);(dest/'tensor-worker-length31').chmod(0o755)
            b=read(dest/'tensor-worker-length31.build.json');b['binary_sha256']=sha(dest/'tensor-worker-length31');b['test_only_fake_worker']=True;put(dest/'tensor-worker-length31.build.json',b)
        m=read(dest/'manifest.json');m['files']={name:sha(dest/name)for name in m['files']};m['test_only_fixture']=True;put(dest/'manifest.json',m);return dest
    def run(package,out,expect,extra=(),pin=None,timeout=240):
        cmd=[sys.executable,'-B',str(package/'runner.py'),str(package),pin or sha(package/'manifest.json'),str(out),'--workers','2','--seconds','200','--native-seconds','180','--total-memory-mib','8192',*extra]
        child=subprocess.Popen(cmd,start_new_session=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            stdout,stderr=child.communicate(timeout=timeout);assert(child.returncode==0)==expect,(cmd,child.returncode,stderr[-4000:])
            if not expect:assert not(out/'complete.json').exists()
            return dict(returncode=child.returncode,stdout=stdout[-1000:],stderr=stderr[-1000:])
        finally:
            try:os.killpg(child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:pass
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            child.wait()
    cases={};real=fixture('real');out=a.output/'real-output';cases['two_real_anchors']=run(real,out,True)
    records=read(out/'production/graphs.json')['records']
    assert [r['graph']['output_words']for r in records]==[q['expected_words']for q in original['queries'][:2]]
    before={str(f.relative_to(out)):(sha(f),f.stat().st_mtime_ns)for f in out.rglob('*.json')}
    cases['exact_resume']=run(real,out,True);assert before=={str(f.relative_to(out)):(sha(f),f.stat().st_mtime_ns)for f in out.rglob('*.json')}
    cases['wrong_external_pin']=run(real,a.output/'wrong-pin-output',False,pin='0'*64)
    cases['memory_budget']=run(real,a.output/'budget-output',False,extra=('--total-memory-mib','4096'))
    bad=fixture('bad-ordinal',lambda q:q['queries'][0].update(query_id=1));cases['bad_ordinal']=run(bad,a.output/'bad-ordinal-output',False)
    bad=fixture('bad-words',lambda q:q['queries'][0]['words'].__setitem__(0,q['queries'][0]['words'][0]^1));cases['bad_physical_tensor']=run(bad,a.output/'bad-words-output',False)
    for name,edit in [('bad-basis',lambda r:r['graph']['witness']['basis_in_logical_rows'].__setitem__(0,0)),('bad-worker-binding',lambda r:r.update(native_worker_sha256='0'*64))]:
        dest=a.output/(name+'-output');shutil.copytree(out,dest);(dest/'complete.json').unlink();r=read(dest/'production/000000.json');edit(r);put(dest/'production/000000.json',r)
        cases[name]=run(real,dest,False)
    graph=json.dumps(records[0]['graph'])
    for name,hanging in [('successful-child-cleanup',False),('timeout-child-cleanup',True)]:
        pidfile=(a.output/(name+'.pid')).resolve()
        code='#!/usr/bin/env python3\nimport json,os,signal,time\npid=os.fork()\nif pid==0:\n signal.signal(signal.SIGTERM,signal.SIG_IGN)\n fd=os.open(os.devnull,os.O_RDWR)\n for d in (0,1,2):os.dup2(fd,d)\n open('+repr(str(pidfile))+',"w").write(str(os.getpid()))\n while True:time.sleep(1)\nwhile not os.path.exists('+repr(str(pidfile))+'):time.sleep(.01)\n'
        code+=('while True:time.sleep(1)\n'if hanging else'print('+repr(graph)+',flush=True)\n')
        fake=fixture(name,fake=code);cases[name]=run(fake,a.output/(name+'-output'),not hanging,extra=('--native-seconds','1'),timeout=20)
        assert pidfile.exists();pid=int(pidfile.read_text());end=time.monotonic()+3
        while not dead(pid)and time.monotonic()<end:time.sleep(.05)
        assert dead(pid),'Resistant owned child survived';cases[name]['child_dead']=True
    report=dict(schema='d2-q11-graph-farm-linux-control-v2',status='PASS',manifest_sha256=a.manifest_sha256,control_sha256=sha(Path(__file__)),cases=cases,
                exact_original_output_words=True,complete_physical_domain=False,scope='Only resource wrapper/source/basis/resume/fault controls on two already certified outputs.')
    put(a.output/'audit.json',report);print(json.dumps(dict(status='PASS',cases=len(cases),audit_sha256=sha(a.output/'audit.json'))),flush=True)

if __name__=='__main__':main()
