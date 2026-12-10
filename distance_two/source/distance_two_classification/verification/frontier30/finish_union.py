"""Checkpointed orchestration of the frozen four-sector cutoff-30 publication.

Only a separately audited complete attempt is renamed to the final directory.
An interrupted producer is preserved and restarted in a fresh attempt; completed
producer output is reused for a fresh independent audit. No partial gzip/SQL
stream is treated as a completed publication.
"""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time

H = Path(__file__).resolve().parent
D = H.parents[1]
CONTROL = H/'final-union-run'
OUTPUT = D/'results/frontier-through30'
PINNED = {
    'results/nonalternating-through30/certification.json': '29a14da0bbbe061a8e69fb4ace18dd8d3de0e571abc8249ebad74c8fa50fc783',
    'results/alternating30-closed-sectors/certification.json': 'f17c79f07ee5d56ead05c0efbf1c95fffa74a011c485f1392dad02cfd8d56c20',
    'verification/frontier30/domain-preflight.json': '99a0d166133aefd0ad41175b945a21917a3dad3b97bb5c4df882900622d379a0',
}
REQUIRED = [
    'results/alternating10-through30/certification.json',
    'results/alternating10-through30/publication.json',
    'results/unit30-q11-v1/certification.json',
]

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p): return json.loads(p.read_bytes())
def save(p,value):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.'+p.name,delete=False) as f:
        tmp=Path(f.name);f.write((json.dumps(value,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def relative(p): return str(p.resolve().relative_to(D))

def make_plan():
    missing=[n for n in REQUIRED if not (D/n).is_file()]
    if missing: return None,missing
    for name,pin in PINNED.items(): assert sha(D/name)==pin
    q10=read(D/REQUIRED[0]);q11=read(D/REQUIRED[2]);pub=read(D/REQUIRED[1])
    assert q10['status']=='PASS' and q10['schema']=='d2-alternating10-through30-certification-v1'
    assert q10['sector_complete_through30'] is True and q10['maximum_input_length']==30 and q10['distance']==2 and q10['intrinsic_k']==10 and q10['alternating']
    assert q11['status']=='PASS' and q11['schema']=='d2-alternating11-through30-sector-certification-v1'
    assert q11['complete_within_stated_sector'] is True and q11['maximum_length']==30 and q11['exact_distance']==2 and q11['intrinsic_dimension']==11 and q11['output_condition']=='alternating'
    assert pub['status']=='PASS' and pub['schema']=='d2-alternating10-through30-frontier-v1' and pub['certification_sha256']==sha(D/REQUIRED[0])
    sectors=[dict(role='nonalternating',certificate='results/nonalternating-through30/certification.json',format='json_object_gz',file='frontier.json.gz'),
             dict(role='alternating_closed',certificate='results/alternating30-closed-sectors/certification.json',format='jsonl_gz',file='frontier.jsonl.gz'),
             dict(role='alternating10',certificate=REQUIRED[0],format='q10_official_minima',publication_sha256=sha(D/REQUIRED[1])),
             dict(role='alternating11',certificate=REQUIRED[2],format='jsonl_gz',file='frontier.jsonl.gz')]
    for e in sectors:e['certificate_sha256']=sha(D/e['certificate'])
    return dict(schema='d2-frontier30-four-sector-plan-v1',maximum_input_length=30,
                domain_preflight='verification/frontier30/domain-preflight.json',
                domain_preflight_sha256=PINNED['verification/frontier30/domain-preflight.json'],sectors=sectors),[]

def attempt_action(folder):
    if not folder.exists():return 'produce'
    p=folder/'publication.json'
    if not p.is_file():return 'preserve_and_restart'
    try: value=read(p)
    except (ValueError,OSError):return 'preserve_and_restart'
    assert value['schema']=='d2-through30-four-sector-publication-v1' and value['status']=='PASS' and value['complete_within_scope'] is True
    return 'audit'

def verify_finished(folder,plan_pin):
    cert=read(folder/'certification.json');pub=read(folder/'publication.json')
    assert cert['schema']=='d2-through30-four-sector-certification-v1' and cert['status']=='PASS' and cert['complete_within_scope'] is True
    assert cert['maximum_input_length']==30 and cert['exact_distance']==2 and cert['exact_prior_rows_retained']==156633
    assert cert['plan']['sha256']==plan_pin==pub['plan_sha256']
    assert cert['publication_sha256']==sha(folder/'publication.json')
    assert sha(D/cert['independent_audit']['path'])==cert['independent_audit']['sha256']
    assert cert['files']==pub['files']
    for name,pin in cert['files'].items():assert sha(folder/name)==pin
    return cert

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--watch',action='store_true')
    p.add_argument('--release',type=Path,default=H/'final-union-watcher-source-manifest.json');p.add_argument('--release-sha256',required=True);a=p.parse_args()
    assert sha(a.release)==a.release_sha256;release=read(a.release)
    assert release['schema']=='d2-final-union-watcher-source-v1'
    expected={'verification/frontier30/'+n for n in ['finish_union.py','union.py','union_contract.py','union_audit_v2.py']}|{'baseline/indexed_domain/json_stream.py','baseline/staged_production/process_control.py'}
    assert set(release['sources'])==expected
    for name,pin in release['sources'].items():assert sha(D/name)==pin
    sys.path.insert(0,str(D/'baseline/staged_production'));import process_control
    process_control.install_handlers()
    CONTROL.mkdir(exist_ok=True)
    with (CONTROL/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        statepath=CONTROL/'state.json'
        state=read(statepath) if statepath.exists() else dict(schema='d2-final-union-watcher-state-v1',release_sha256=a.release_sha256,phase='waiting',attempt=0,preserved_incomplete=[])
        assert state['schema']=='d2-final-union-watcher-state-v1' and state['release_sha256']==a.release_sha256
        save(statepath,state)
        while True:
            plan,missing=make_plan()
            if plan is not None:break
            if state['phase']!='waiting':raise RuntimeError('Previously admitted official certificate disappeared')
            if state.get('missing')!=missing:
                state['missing']=missing;save(statepath,state);print(json.dumps(dict(status='WAITING',missing=missing)),flush=True)
            if not a.watch:return
            time.sleep(30)
        planpath=CONTROL/'plan.json'
        if planpath.exists():assert read(planpath)==plan,'Previously pinned sector publication changed'
        else:save(planpath,plan)
        planpin=sha(planpath)
        if 'plan_sha256' in state:assert state['plan_sha256']==planpin
        state['plan_sha256']=planpin;state.pop('missing',None)
        if OUTPUT.exists():
            cert=verify_finished(OUTPUT,planpin);state.update(phase='complete',certification_sha256=sha(OUTPUT/'certification.json'));save(statepath,state);print(json.dumps(dict(status='PASS',output=relative(OUTPUT),rows=cert['pareto_triples'])),flush=True);return
        while True:
            folder=D/'results'/('.frontier-through30-attempt-%03d'%state['attempt'])
            action=attempt_action(folder)
            if action!='preserve_and_restart':break
            state['preserved_incomplete'].append(relative(folder));state['attempt']+=1;save(statepath,state)
        def invoke(script,args,phase):
            state['phase']=phase;save(statepath,state)
            log=CONTROL/('attempt-%03d-%s-%d.log'%(state['attempt'],phase,time.time_ns()))
            with log.open('wb')as f:
                child=process_control.start([sys.executable,'-B',str(H/script),*map(str,args)],separate_group=True,stdout=f,stderr=subprocess.STDOUT)
                try:
                    code=child.wait()
                    if code:raise RuntimeError('%s failed (%s); log %s'%(phase,code,log))
                finally:process_control.finished(child)
        if action=='produce':invoke('union.py',[planpath,planpin,folder],'producing')
        pub=read(folder/'publication.json');assert pub['plan_sha256']==planpin and pub['complete_within_scope'] is True
        state['publication_sha256']=sha(folder/'publication.json');state['phase']='produced';save(statepath,state)
        if not(folder/'certification.json').exists():
            audit=CONTROL/('attempt-%03d-independent-%d.json'%(state['attempt'],time.time_ns()))
            invoke('union_audit_v2.py',[planpath,planpin,folder,state['publication_sha256'],audit],'auditing')
        cert=verify_finished(folder,planpin)
        assert not OUTPUT.exists();folder.rename(OUTPUT)
        state.update(phase='complete',certification_sha256=sha(OUTPUT/'certification.json'));save(statepath,state)
        print(json.dumps(dict(status='PASS',output=relative(OUTPUT),rows=cert['pareto_triples'],classes=cert['output_classes'],certification_sha256=state['certification_sha256'])),flush=True)

if __name__=='__main__':main()
