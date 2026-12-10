"""Freeze reviewed seed/range sources; register one finite near-term seed on each cluster."""
import hashlib,io,json,shlex,subprocess,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
sys.path.insert(0,str(D2/'cluster'))
from submit_recorded import submit

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def main():
 registration=HERE/'seed-registration.json'
 if registration.exists():raise ValueError('Seed campaign already registered')
 parent=D2/'baseline/marked_layers/production-source-manifest.json';required=json.loads(parent.read_text())['sources'];names=set()
 for name,digest in required.items():
  if sha(ROOT/name)!=digest:raise ValueError('Changed reviewed source '+name)
  if not name.startswith('code/code/native/'):names.add(name)
 names.update(str((HERE/f).relative_to(ROOT)) for f in ['worker.cpp','label_space.hpp','build.py','driver.py','indexed.py','batch.py','cluster.sbatch','deploy_seed.py'])
 names.add(str(parent.relative_to(ROOT)));names.add('distance_two_classification/baseline/staged_production/process_control.py')
 files={name:(ROOT/name).read_bytes() for name in sorted(names)};package=encoded(dict(schema='d2-unit-distributed-seed-snapshot-v1',files={name:hashlib.sha256(body).hexdigest() for name,body in files.items()},parent_manifest_sha256=sha(parent)));stem='unit-distributed-'+hashlib.sha256(package).hexdigest()[:16];files['deployment-manifest.json']=package
 archive=D2/'staging'/(stem+'.tar.gz')
 with tarfile.open(archive,'w:gz') as t:
  for name,body in files.items():info=tarfile.TarInfo(name);info.size=len(body);info.mode=0o600;t.addfile(info,io.BytesIO(body))
 (D2/'staging'/(stem+'.manifest.json')).write_bytes(package)
 record=dict(schema='d2-unit-distributed-seed-registration-v1',snapshot=stem,archive_sha256=sha(archive),campaign='unit28-distributed-'+stem,jobs=[],budget=dict(maximum_nodes=2,maximum_hours_per_job=1,maximum_initial_reserved_node_hours=2));registration.write_bytes(encoded(record))
 installer='''from pathlib import Path
import sys,hashlib,json,tarfile
root=Path(sys.argv[1]);stem=sys.argv[2];archive=root/(stem+'.tar.gz');assert hashlib.sha256(archive.read_bytes()).hexdigest()==sys.argv[3];out=root/stem;out.mkdir()
with tarfile.open(archive) as t:t.extractall(out,filter='data')
m=(out/'deployment-manifest.json').read_bytes();assert hashlib.sha256(m).hexdigest()[:16]==stem.split('-')[-1]
for name,h in json.loads(m)['files'].items():assert hashlib.sha256((out/name).read_bytes()).hexdigest()==h
print(out)'''
 targets=[('engaging','engaging-a_wills.sock','a_wills@orcd-login.mit.edu','/home/a_wills/distance_two_classification',28,5,8,64),('perlmutter','perlmutter-adam.sock','adam@perlmutter.nersc.gov','/global/homes/a/adam/distance_two_classification',26,4,4,32)]
 for cluster,socket,host,project,n,q,workers,memory in targets:
  ssh=['ssh','-S',str(Path.home()/'.ssh'/socket),'-o','BatchMode=yes','-o','ProxyCommand=false']
  subprocess.run(['rsync','-az','-e',shlex.join(ssh),str(archive),host+':'+project+'/source/'],check=True)
  subprocess.run(ssh+[host,shlex.join([project+'/env/bin/python','-c',installer,project+'/source',stem,sha(archive)])],check=True)
  command=['sbatch','--parsable','--job-name=d2-unit-seed-'+str(n),'--chdir='+project,'--output='+project+'/logs/d2-unit-seed-%j.log','-N','1','-n','1','-t','00:30:00']
  if cluster=='engaging':command+=['-p','mit_normal','-A','mit_amf_advanced_cpu','--qos=mit_amf_advanced_cpu','-c',str(workers),'--mem='+str(memory)+'G']
  else:command+=['-A','m5306','-C','cpu','-q','shared','-c',str(2*workers),'--mem='+str(memory)+'G']
  command+=[project+'/source/'+stem+'/distance_two_classification/baseline/unit_distributed/cluster.sbatch',cluster,stem,record['campaign'],'seed',str(n),str(q),str(workers),'1500','1','0','256',str(memory)]
  job=submit(cluster,stem,command);record['jobs'].append(dict(cluster=cluster,job_id=job,n=n,q=q,phase='complete-parent-seed',command=command));registration.write_bytes(encoded(record));print(cluster,job,stem,flush=True)
if __name__=='__main__':main()
