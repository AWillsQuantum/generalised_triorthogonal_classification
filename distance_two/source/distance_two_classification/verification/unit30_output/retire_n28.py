"""Retire an explicit, reviewed list of superseded n28 jobs; preserve all files."""
import datetime, hashlib, json, pathlib, shlex, subprocess
D=pathlib.Path(__file__).resolve().parents[2]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text())
frontier=D/'results/frontier-through28-unit10-11-12-catalog9-witnesses.json'; f=read(frontier)
assert [(x['n'],x['r'],x['k']) for x in f['unresolved_tasks']]==[(28,1,9)]
evidence={str(frontier.relative_to(D)):sha(frontier)}
for q in (11,12):
 a=D/f'verification/unit_mid/q{q}-pareto-audit.json';j=read(a);assert j['status']=='PASS'
 evidence[str(a.relative_to(D))]=sha(a)
 for p,h in j['evidence'].items():
  if p.startswith(f'results/unit-mid-q{q}-v1/'):
   assert sha(D/p)==h;evidence[p]=h
jobs={'engaging':[32358427,32358429,32358437,32358439,32358442], 'perlmutter':[62910781,62910784,62912310,62912311,62916734,62911768,62911769,62911770]}
configs={'engaging':('engaging-a_wills.sock','a_wills@orcd-login.mit.edu','a_wills'), 'perlmutter':('perlmutter-adam.sock','adam@perlmutter.nersc.gov','adam')}
log={'schema':'d2-explicit-superseded-job-retirement-v1','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reason':'n28 nonunit tasks and unit k11/12/13 have complete admitted outputs; n28 unit k9 remains open and is excluded from this retirement','files_preserved':True,'evidence':evidence,'clusters':{}}
for site,ids in jobs.items():
 sock,host,user=configs[site];ssh=['ssh','-S',str(pathlib.Path.home()/'.ssh'/sock),'-o','BatchMode=yes','-o','ProxyCommand=false',host]
 def run(args):return subprocess.check_output(ssh+[shlex.join(args)],text=True)
 before=run(['squeue','-h','-u',user,'-o','%i|%j|%T|%M|%C|%R']);states={int(x.split('|')[0]):x for x in before.splitlines() if x.split('|')[0].isdigit()}
 registrations={}
 for i in ids:
  p=D/f'cluster/submission-{site}-{i}.json';j=read(p);assert j['cluster']==site and int(j['job_id'])==i
  registrations[str(i)]={'path':str(p.relative_to(D)),'sha256':sha(p),'registration':j,'queue_before':states.get(i)}
 active=[i for i in ids if i in states]
 if active:run(['scancel',*map(str,active)])
 after=run(['squeue','-h','-u',user,'-o','%i|%j|%T|%M|%C|%R'])
 log['clusters'][site]={'explicit_reviewed_ids':ids,'cancel_requested':active,'registrations':registrations,'queue_before':before,'queue_after':after}
 print(site,'cancel requested',active,flush=True)
log['source_sha256']=sha(pathlib.Path(__file__))
p=D/'cluster/n28-superseded-jobs-retired-20261209.json';assert not p.exists();p.write_text(json.dumps(log,indent=2)+'\n');print(p)
