"""Submit complementary indexed q6 range sets with one cross-platform tested binary."""
from pathlib import Path
import hashlib,json,shlex,subprocess,sys
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'cluster'))
from submit_recorded import submit

def main():
 dest=HERE/'q6-registration.json'
 if dest.exists():raise ValueError('q6 pilot already registered')
 seed=json.loads((HERE/'seed-registration.json').read_text());snapshot=seed['snapshot'];campaign=seed['campaign'];script=HERE/'portable_batch.sbatch';body=script.read_bytes();digest=hashlib.sha256(body).hexdigest();name='unit-portable-batch-'+digest[:16]+'.sbatch';smoke=json.loads((HERE/'portable-smoke.json').read_text());assert smoke['passed']
 report=dict(snapshot=snapshot,campaign=campaign,script_sha256=digest,worker_sha256=smoke['binary_sha256'],parent_index_sha256=hashlib.sha256((HERE/'cluster-data/indexes/n28-q5/index.json').read_bytes()).hexdigest(),jobs=[]);dest.write_text(json.dumps(report,indent=2)+'\n')
 for cluster,socket,host,project,slot in [('engaging','engaging-a_wills.sock','a_wills@orcd-login.mit.edu','/home/a_wills/distance_two_classification',0),('perlmutter','perlmutter-adam.sock','adam@perlmutter.nersc.gov','/global/homes/a/adam/distance_two_classification',1)]:
  ssh=['ssh','-S',str(Path.home()/'.ssh'/socket),'-o','BatchMode=yes','-o','ProxyCommand=false'];remote=project+'/source/'+name
  subprocess.run(['rsync','-az','-e',shlex.join(ssh),str(script),host+':'+remote],check=True)
  subprocess.run(ssh+[host,shlex.join([project+'/env/bin/python','-c','from pathlib import Path;import sys,hashlib;assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2]',remote,digest])],check=True)
  command=['sbatch','--parsable','--job-name=d2-unit28-q6-'+cluster,'--chdir='+project,'--output='+project+'/logs/d2-unit28-q6-%j.log','-N','1','-n','1']
  if cluster=='engaging':command+=['-p','mit_preemptable','-A','mit_general','--qos=normal','-c','8','--mem=32G','-t','00:10:00'];workers=8;memory=32;seconds=500;build='unit-distributed-'+snapshot
  else:command+=['-A','m5306','-C','cpu','-q','regular','-c','256','-t','00:05:00'];workers=16;memory=64;seconds=240;build='portable-'+snapshot
  command+=[remote,cluster,snapshot,campaign,build,'28','5',str(workers),'2',str(slot),str(seconds),str(memory)]
  job=submit(cluster,snapshot,command);report['jobs'].append(dict(cluster=cluster,job_id=job,segment_modulo=2,segment_residue=slot,command=command));dest.write_text(json.dumps(report,indent=2)+'\n');print(cluster,job,flush=True)
if __name__=='__main__':main()
