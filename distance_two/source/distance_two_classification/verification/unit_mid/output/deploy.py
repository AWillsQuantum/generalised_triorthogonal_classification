"""Freeze, stage and register bounded exact unit n28 normalization jobs."""
import argparse,hashlib,json,pathlib,shlex,shutil,subprocess,sys
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[2]
sys.path.insert(0,str(D2/'cluster'))
from submit_recorded import submit
CFG=json.loads((D2/'cluster/config.json').read_bytes())['clusters']
TARGETS={'engaging':('engaging-a_wills.sock','a_wills@orcd-login.mit.edu'),'perlmutter':('perlmutter-adam.sock','adam@perlmutter.nersc.gov')}
CORPUS='unit-mid-input-2d91eda77bdcf283';PIN='2d91eda77bdcf2834aab431cf10976de4deb0cd6cd8f8be109a216512f8c77ec'
FILES=('stream_batch.py','algebra.py','process_control.py','normalize.cpp','cluster.sbatch')
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(p,v):
 t=p.with_suffix('.writing');t.write_bytes(encode(v));t.replace(p)
def ssh(site):
 sock,host=TARGETS[site];return ['ssh','-S',str(pathlib.Path.home()/'.ssh'/sock),'-o','BatchMode=yes','-o','ProxyCommand=false',host]
def main():
 p=argparse.ArgumentParser();p.add_argument('--submit',action='store_true');a=p.parse_args()
 assert sha(D2/'staging'/CORPUS/'manifest.json')==PIN
 m={f:sha(H/f) for f in FILES};data=encode(m);release='unit-mid-'+hashlib.sha256(data).hexdigest()[:16]
 src=D2/'staging'/release;src.mkdir(exist_ok=True)
 for f in FILES:
  if (src/f).exists():assert sha(src/f)==m[f]
  else:shutil.copyfile(H/f,src/f)
 (src/'manifest.json').write_bytes(data)
 assert json.loads((H/'runtime-validation/audit.json').read_bytes())['runner_sha256']==m['stream_batch.py']
 assert json.loads((H/'local-part12-final/receipt.json').read_bytes())['identity']['source_sha256']['stream_batch.py']==m['stream_batch.py']
 plans=[];parts=json.loads((D2/'staging'/CORPUS/'manifest.json').read_bytes())['parts']
 for tag,part in sorted(parts.items()):
  site='engaging' if part['part']<part['parts']//2 else 'perlmutter';cfg=CFG[site]
  output=cfg['home']+'/logs/'+release+'/'+tag+'-%j.log'
  command=['sbatch','--parsable','--nodes=1','--ntasks=1','--time=00:20:00','--mem=8G','--job-name=d2-mid-'+tag,'--output='+output]
  if site=='engaging':command+=['--cpus-per-task=3','--partition=mit_normal','--account=mit_amf_advanced_cpu','--qos=mit_amf_advanced_cpu']
  else:command+=['--cpus-per-task=6','--constraint=cpu','--qos=shared','--account=m5306']
  command+=[cfg['home']+'/source/'+release+'/cluster.sbatch',site,release,CORPUS,PIN,tag,'3']
  plans.append(dict(site=site,part=tag,records=part['records'],command=command))
 plan=dict(schema='d2-unit-mid-cluster-plan-v1',release=release,source_manifest_sha256=sha(src/'manifest.json'),input_manifest_sha256=PIN,parts=plans,source_sha256=m,deploy_sha256=sha(__file__))
 planfile=H/(release+'-plan.json')
 if planfile.exists():assert json.loads(planfile.read_bytes())==plan
 else:save(planfile,plan)
 if not a.submit:print(json.dumps(dict(release=release,plan=str(planfile),jobs=len(plans))));return
 jobsfile=H/(release+'-jobs.json');jobs=json.loads(jobsfile.read_bytes()) if jobsfile.exists() else dict(schema='d2-unit-mid-submitted-v1',release=release,plan_sha256=sha(planfile),jobs=[])
 assert jobs['plan_sha256']==sha(planfile)
 for site,cfg in CFG.items():
  dirs=[cfg['home']+'/source/'+release,cfg['home']+'/logs/'+release,cfg['scratch']+'/input/'+CORPUS]
  subprocess.run(ssh(site)+[shlex.join(['mkdir','-p',*dirs])],check=True)
  rshell=shlex.join(ssh(site)[:-1]);host=TARGETS[site][1]
  subprocess.run(['rsync','-a','--checksum','-e',rshell,str(src)+'/',host+':'+dirs[0]+'/'],check=True)
  subprocess.run(['rsync','-a','--checksum','-e',rshell,str(D2/'staging'/CORPUS)+'/',host+':'+dirs[2]+'/'],check=True)
 for item in plans:
  if any(j['part']==item['part'] for j in jobs['jobs']):continue
  job=submit(item['site'],release,item['command']);record=dict(item,job_id=job)
  jobs['jobs'].append(record);save(jobsfile,jobs);print(json.dumps(record),flush=True)
 print(json.dumps(dict(release=release,registered=len(jobs['jobs']),record=str(jobsfile))))
if __name__=='__main__':main()
