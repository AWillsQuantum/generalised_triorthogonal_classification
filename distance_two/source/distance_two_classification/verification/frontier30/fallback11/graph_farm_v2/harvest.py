"""Freeze completed positive graph checkpoints and atomically advertise their exact pins."""
import argparse,fcntl,json,os,shlex,shutil,signal,subprocess,tempfile,time
from pathlib import Path
from prepare import D2,read,sha,save
from admit import checked_maps

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('registration',type=Path);p.add_argument('registration_sha256');p.add_argument('--seconds',type=int,default=180);a=p.parse_args()
    assert 0<a.seconds<=600 and sha(a.registration)==a.registration_sha256;registration=read(a.registration)
    assert registration['schema']=='d2-q11-positive-graph-farm-submission-v2'and registration['cluster']=='perlmutter'and registration['registered']is True
    stage=registration['snapshot'];pin=registration['manifest_sha256'];assert stage=='q11-graph-farm-v2-'+pin[:16]
    assert registration['remote_output']=='/pscratch/sd/a/adam/distance_two_classification/results/'+stage
    source=D2/'staging'/stage;assert sha(source/'manifest.json')==pin
    recorded=read(D2/'cluster'/('submission-perlmutter-%d.json'%registration['job_id']));assert recorded['snapshot']==stage
    output=D2/'results/perlmutter'/stage;output.mkdir(parents=True,exist_ok=True)
    with (output/'harvest.lock').open('a')as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);incoming=Path(tempfile.mkdtemp(prefix='.incoming-',dir=output))
        ssh=['ssh','-S',str(Path.home()/'.ssh/perlmutter-adam.sock'),'-o','BatchMode=yes','-o','ProxyCommand=false']
        command=['rsync','-a','--include='+'[0-9]'*6+'.json','--exclude=*','-e',shlex.join(ssh),'adam@perlmutter.nersc.gov:'+registration['remote_output']+'/production/',str(incoming)+'/']
        def stop(*_):raise InterruptedError('Positive harvest interrupted')
        for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,stop)
        child=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        try:
            out,err=child.communicate(timeout=a.seconds)
            if child.returncode:
                if child.returncode==23 and b'No such file or directory'in err:
                    print(json.dumps(dict(ready=False,reason='Regular batch has not produced checkpoints')));shutil.rmtree(incoming);return
                raise RuntimeError(err.decode(errors='replace')[-3000:])
        finally:
            for sig in(signal.SIGTERM,signal.SIGKILL):
                try:os.killpg(child.pid,sig)
                except ProcessLookupError:pass
                try:child.wait(timeout=.2)
                except subprocess.TimeoutExpired:pass
            child.wait()
        maps,admission=checked_maps(source,pin,incoming)
        if not maps:shutil.rmtree(incoming);print(json.dumps(dict(ready=False,reason='No completed positive checkpoints')));return
        save(incoming/'admission.json',admission);ap=sha(incoming/'admission.json');snapshot=output/('checkpoints-'+ap[:16])
        if snapshot.exists():
            assert sha(snapshot/'admission.json')==ap
            for name,want in admission['records_sha256'].items():assert sha(snapshot/name)==want
            shutil.rmtree(incoming)
        else:incoming.rename(snapshot)
        entry=dict(stage=stage,manifest_sha256=pin,registration_sha256=a.registration_sha256,checkpoint_directory=str(snapshot.relative_to(D2)),admission_sha256=ap)
        handoff=D2/'cluster/q11-graph-farm-ready.json'
        with (D2/'cluster/q11-graph-farm-ready.lock').open('a')as shared:
            fcntl.flock(shared,fcntl.LOCK_EX)
            if handoff.exists():
                payload=read(handoff);assert payload['schema']=='d2-q11-farm-positive-handoff-v1'
            else:payload=dict(schema='d2-q11-farm-positive-handoff-v1',batches=[])
            # Keep one latest immutable snapshot per batch; replacing its pointer
            # does not alter any earlier snapshot read by a concurrent consumer.
            previous=[x for x in payload['batches']if x['stage']==stage]
            if previous:
                assert len(previous)==1;old=previous[0];assert old['manifest_sha256']==pin and old['registration_sha256']==a.registration_sha256
                oldproof=D2/old['checkpoint_directory']/'admission.json';assert sha(oldproof)==old['admission_sha256'];older=read(oldproof)
                assert all(admission['records_sha256'].get(n)==v for n,v in older['records_sha256'].items()),'A later snapshot lost or changed a published checkpoint'
            payload['batches']=[x for x in payload['batches']if x['stage']!=stage]+[entry];payload['batches'].sort(key=lambda x:x['stage'])
            temporary=handoff.with_name('.'+handoff.name+'.%d.writing'%os.getpid());temporary.write_text(json.dumps(payload,indent=2)+'\n');temporary.replace(handoff)
        print(json.dumps(dict(ready=True,accepted_queries=admission['accepted_queries'],unresolved_queries=len(admission['unresolved_query_ids']),snapshot=str(snapshot),handoff_sha256=sha(handoff),publisher_sha256=sha(Path(__file__)))),flush=True)

if __name__=='__main__':main()
