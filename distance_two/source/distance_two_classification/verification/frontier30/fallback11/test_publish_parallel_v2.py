"""Real five-anchor equality and fail-closed controls for the separate publisher."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORDS = struct.Struct('>4Q')
BASIS = struct.Struct('>11H')

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read(p): return json.loads(p.read_bytes())
def save(p,x): p.write_text(json.dumps(x,indent=2)+'\n')

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    release=HERE/'parallel-publisher-source-manifest-v2.json';pin=sha(release)
    source=ROOT/'verification/unit_native_output/early28-fallback-control'
    group=source/'groups/groups.json';physical=source/'logical-u32be.bin'
    maps=HERE/'warm-validation-v1/maps';original=HERE/'warm-validation-v1/replayed'
    before={n:sha(maps/n) for n in ['inputs.json','resolved.json','resolutions.sqlite']}
    def command(cache,out,extra=(),physical=physical,pin=pin):
        return [sys.executable,'-B',str(HERE/'publish_parallel_v2.py'),'--publisher-manifest-sha256',pin,
                '--workers',str(a.workers),'--anchor-memory-mib','3072','--total-memory-mib','12288','--groups',str(group),'--expected-sha256',sha(group),
                *map(str,extra),str(physical),str(cache),str(out)]
    def run(cmd,limit=400):
        started=time.monotonic();r=subprocess.run(cmd,capture_output=True,text=True,timeout=limit)
        return r,time.monotonic()-started
    positive=a.output/'replayed'
    r,elapsed=run(command(maps,positive));assert r.returncode==0,r.stderr
    assert (positive/'fallback.jsonl').read_bytes()==(original/'fallback.jsonl').read_bytes()
    new,old=read(positive/'resolution.json'),read(original/'resolution.json')
    for k,v in old.items():
        if k!='verifier_sha256':assert new[k]==v,(k,new[k],v)
    assert new['independently_replayed_pairing_graph_anchors']==5 and new['unsupported_physical']==28
    assert new['verifier_sha256']==sha(HERE/'publish_parallel_v2.py') and new['publisher_manifest_sha256']==pin
    assert new['source_sha256']==read(release)['source_sha256']
    outcomes=[]
    for case in ('wrong_source_pin','missing_ordinal','singular_map','false_canonical_anchor','altered_anchor_result','wrong_physical','over_budget'):
        with tempfile.TemporaryDirectory(dir=a.output)as tmp:
            root=Path(tmp);cache=root/'maps';shutil.copytree(maps,cache);dest=root/'output';extra=[];selected=physical;cpin=pin
            db=sqlite3.connect(cache/'resolutions.sqlite')
            ordinal,raw=db.execute('SELECT ordinal,raw FROM occurrences ORDER BY ordinal LIMIT 1').fetchone()
            if case=='missing_ordinal': db.execute('DELETE FROM occurrences WHERE ordinal=?',(ordinal,))
            elif case=='singular_map': db.execute('UPDATE maps SET basis=? WHERE raw=?',(BASIS.pack(*([1]*11)),raw))
            elif case=='false_canonical_anchor':
                canonical=db.execute('SELECT canonical FROM maps WHERE raw=?',(raw,)).fetchone()[0];assert canonical!=raw
                db.execute('UPDATE maps SET canonical=?,basis=? WHERE raw=?',(raw,BASIS.pack(*(1<<i for i in range(11))),raw))
                db.execute('INSERT INTO anchors VALUES(?,?,?)',(raw,ordinal,json.dumps(dict(canonicalization='pairing-product-graph-v1',output_words=WORDS.unpack(raw)))))
            elif case=='altered_anchor_result':
                key,result=db.execute('SELECT canonical,result FROM anchors LIMIT 1').fetchone();value=json.loads(result);value['output_words'][0]^=1
                db.execute('UPDATE anchors SET result=? WHERE canonical=?',(json.dumps(value),key))
            elif case=='wrong_source_pin': cpin='0'*64
            elif case=='wrong_physical': selected=root/'physical.bin';selected.write_bytes(physical.read_bytes()[:-1]+b'X')
            elif case=='over_budget': extra=['--total-memory-mib','1']
            db.commit();db.close()
            r,seconds=run(command(cache,dest,extra,selected,cpin));assert r.returncode!=0 and not dest.exists(),case
            outcomes.append(dict(case=case,status='rejected',seconds=seconds,last_error=r.stderr.splitlines()[-1]))
    # A deadline must kill a graph's resistant descendant, even when that child
    # redirects stdio and the direct graph process exits quickly on SIGTERM.
    with tempfile.TemporaryDirectory(dir=a.output)as tmp:
        root=Path(tmp);cache=root/'maps';shutil.copytree(maps,cache);pidfile=root/'child.pid';fake=root/'fake-graph'
        child="import os,signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);open("+repr(str(pidfile))+",'w').write(str(os.getpid()));time.sleep(60)"
        fake.write_text('#!'+sys.executable+'\nimport subprocess,time,sys\nsubprocess.Popen([sys.executable,"-c",'+repr(child)+'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\ntime.sleep(60)\n');fake.chmod(0o700)
        pins=read(cache/'inputs.json');pins['original_canonical_worker']=sha(fake);save(cache/'inputs.json',pins);runinfo=read(cache/'resolved.json');runinfo['inputs']=pins;save(cache/'resolved.json',runinfo)
        dest=root/'out';r,seconds=run(command(cache,dest,['--legacy',fake,'--legacy-seconds','2','--workers','1']),15)
        assert r.returncode!=0 and not dest.exists() and pidfile.exists()
        childpid=int(pidfile.read_text())
        status=subprocess.run(['/bin/ps','-o','stat=','-p',str(childpid)],text=True,capture_output=True).stdout.strip()
        assert not status or status.startswith('Z'),status
        outcomes.append(dict(case='timeout_resistant_descendant',status='rejected_and_reaped',seconds=seconds))
    # Direct helper control: a successful graph leader leaves a resistant child
    # with closed stdio. Even success must kill that owned group before return.
    with tempfile.TemporaryDirectory(dir=a.output)as tmp:
        import importlib.util
        from types import SimpleNamespace
        root=Path(tmp);pidfile=root/'success-child.pid';fake=root/'successful-graph'
        db=sqlite3.connect(f'file:{(maps/"resolutions.sqlite").resolve()}?mode=ro',uri=True)
        canonical,ordinal,result=db.execute('SELECT canonical,ordinal,result FROM anchors LIMIT 1').fetchone();db.close()
        anchor_result=json.loads(result)
        child="import os,signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);open("+repr(str(pidfile))+",'w').write(str(os.getpid()));time.sleep(60)"
        fake.write_text('#!'+sys.executable+'\nimport subprocess,time,sys,os\nsubprocess.Popen([sys.executable,"-c",'+repr(child)+'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)\nwhile not os.path.exists('+repr(str(pidfile))+'):time.sleep(.01)\nprint('+repr(result)+')\n');fake.chmod(0o700)
        spec=importlib.util.spec_from_file_location('parallel_publisher_v2',HERE/'publish_parallel_v2.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);module.WORDS=WORDS
        sys.path.insert(0,str(ROOT/'baseline/staged_production'));import process_control
        args=SimpleNamespace(legacy=fake,workers=1,anchor_memory_mib=3072,total_memory_mib=3072,legacy_seconds=5)
        assert module.replay_anchors([(canonical,ordinal,anchor_result,[])],args,process_control)==1
        childpid=int(pidfile.read_text());deadline=time.monotonic()+2
        while True:
            status=subprocess.run(['/bin/ps','-o','stat=','-p',str(childpid)],text=True,capture_output=True).stdout.strip()
            if not status or status.startswith('Z'):break
            assert time.monotonic()<deadline,status;time.sleep(.02)
        outcomes.append(dict(case='successful_leader_resistant_descendant',status='success_group_cleaned'))
    assert before=={n:sha(maps/n)for n in before}
    save(a.output/'audit.json',dict(schema='d2-unit11-parallel-fallback-controls-v1',status='PASS',publisher_manifest_sha256=pin,
        source_sha256=read(release)['source_sha256'],test_source_sha256=sha(Path(__file__)),source_groups_sha256=sha(group),
        physical_sha256=sha(physical),original_resolution_sha256=sha(original/'resolution.json'),parallel_resolution_sha256=sha(positive/'resolution.json'),
        identical_fallback_jsonl_sha256=sha(positive/'fallback.jsonl'),physical_occurrences=28,new_fresh_graph_anchors=5,
        positive_seconds=elapsed,workers=a.workers,immutable_solver_inputs=before,controls=outcomes))
    print(json.dumps(dict(status='PASS',positive_seconds=elapsed,faults=len(outcomes),audit_sha256=sha(a.output/'audit.json'))),flush=True)

if __name__=='__main__':main()
