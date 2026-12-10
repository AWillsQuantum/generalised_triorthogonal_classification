"""Register exact q6 finalization then four disjoint q7 augmentation jobs."""
import hashlib,io,json,shlex,subprocess,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'cluster'))
from submit_recorded import submit

def main():
 dest=HERE/'q7-registration.json'
 if dest.exists():raise ValueError('Upward q7 pipeline already registered')
 seed=json.loads((HERE/'seed-registration.json').read_text());producer=seed['snapshot'];campaign=seed['campaign'];files={name:(HERE/name).read_bytes() for name in ['finalize.py','finalize.sbatch']};manifest=json.dumps({name:hashlib.sha256(body).hexdigest() for name,body in files.items()},sort_keys=True).encode();stem='unit-finalize-'+hashlib.sha256(manifest).hexdigest()[:16];files['manifest.json']=manifest;archive=D2/'staging'/(stem+'.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for name,body in files.items():info=tarfile.TarInfo(name);info.size=len(body);info.mode=0o600;t.addfile(info,io.BytesIO(body))
 project='/home/a_wills/distance_two_classification';host='a_wills@orcd-login.mit.edu';ssh=['ssh','-S',str(Path.home()/'.ssh/engaging-a_wills.sock'),'-o','BatchMode=yes','-o','ProxyCommand=false'];subprocess.run(['rsync','-az','-e',shlex.join(ssh),str(archive),host+':'+project+'/source/'],check=True)
 install='''from pathlib import Path
import json,hashlib,tarfile,sys
src=Path(sys.argv[1]);stem=sys.argv[2];out=src/stem;out.mkdir()
with tarfile.open(src/(stem+'.tar.gz')) as t:t.extractall(out,filter='data')
manifest=(out/'manifest.json').read_bytes();assert hashlib.sha256(manifest).hexdigest()[:16]==stem.split('-')[-1]
for name,digest in json.loads(manifest).items():assert hashlib.sha256((out/name).read_bytes()).hexdigest()==digest'''
 subprocess.run(ssh+[host,shlex.join([project+'/env/bin/python','-c',install,project+'/source',stem])],check=True)
 base=['sbatch','--parsable','--chdir='+project,'-p','mit_preemptable','-A','mit_general','--qos=normal','-N','1','-n','1']
 cmd=[*base,'--job-name=d2-unit28-q6-union','--output='+project+'/logs/d2-unit28-q6-union-%j.log','--dependency=afterok:32355997','-c','1','--mem=8G','-t','00:25:00',project+'/source/'+stem+'/finalize.sbatch',producer,stem,campaign]
 union=submit('engaging',stem,cmd);report=dict(schema='d2-upward-q7-registration-v1',producer_snapshot=producer,supplement_snapshot=stem,campaign=campaign,union_job_id=union,union_command=cmd,expected_parent_orbits=224236,expected_segments=438,jobs=[]);dest.write_text(json.dumps(report,indent=2)+'\n');print('union',union,flush=True)
 script=HERE/'portable_batch.sbatch';name='unit-portable-batch-'+hashlib.sha256(script.read_bytes()).hexdigest()[:16]+'.sbatch'
 for slot in range(4):
  cmd=[*base,'--job-name=d2-unit28-q7-'+str(slot),'--output='+project+'/logs/d2-unit28-q7-'+str(slot)+'-%j.log','--dependency=afterok:'+str(union),'-c','8','--mem=32G','-t','00:30:00',project+'/source/'+name,'engaging',producer,campaign,'unit-distributed-'+producer,'28','6','8','4',str(slot),'1500','32']
  job=submit('engaging',producer,cmd);report['jobs'].append(dict(cluster='engaging',job_id=job,segment_modulo=4,segment_residue=slot,command=cmd));dest.write_text(json.dumps(report,indent=2)+'\n');print('q7',slot,job,flush=True)
if __name__=='__main__':main()
