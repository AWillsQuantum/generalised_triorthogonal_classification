"""Genuine disjoint native executions and adversarial platform authority tests."""
import copy, hashlib, json, os, pathlib, subprocess, sys
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,v):p.write_text(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n')
def main():
 out=H/'collect-multiplatform-controls';out.mkdir(exist_ok=False)
 plan=H/'pilot-plan.json';physical=H.parents[1]/'baseline/projective_compact/pilot-q11-1024/logical-u32be.bin';worker=H/'build-v2/worker';audit=H/'build-v2/audit'
 alternate=out/'audit';subprocess.run([sys.executable,'-B',str(H/'build_audit.py'),'--output',str(alternate)],check=True,capture_output=True)
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 entries=[]
 for i,checker in enumerate((audit,alternate)):
  campaign=out/f'platform-{i}'
  subprocess.run([sys.executable,'-B',str(H/'run.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--input',str(physical),'--output',str(campaign),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(checker),'--audit-build-sha256',sha(checker.with_suffix('.build.json')),'--shards','2','--shard',str(i),'--workers','2','--seconds','30','--native-seconds','10','--memory-mib','3072','--total-memory-mib','8192','--local-no-address-cap'],check=True,capture_output=True,env=env)
  rp=campaign/f'shard-{i:04d}-of-0002.json'
  entries.append(dict(directory=campaign.name,identity_sha256=sha(campaign/'identity.json'),reports=[dict(file=rp.name,sha256=sha(rp))]))
 assert entries[0]['identity_sha256']!=entries[1]['identity_sha256']
 authority=out/'campaigns.json';value=dict(schema='d2-unit-native-disjoint-platform-campaigns-v1',plan_sha256=sha(plan),campaigns=entries);put(authority,value)
 collector=H/'collect-build/collect'
 def command(destination,authority=authority):
  return [sys.executable,'-B',str(H/'collect_multiplatform.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--campaigns',str(authority),'--campaigns-sha256',sha(authority),'--worker',str(collector),'--build-sha256',sha(collector.with_suffix('.build.json')),'--output',str(destination),'--fan-in','2','--seconds','30']
 subprocess.run(command(out/'groups'),check=True,capture_output=True);before=sha(out/'groups/groups.json');subprocess.run(command(out/'groups'),check=True,capture_output=True);assert sha(out/'groups/groups.json')==before
 g=json.loads((out/'groups/groups.json').read_bytes());old=json.loads((H/'collect-pipeline-final/real30/groups.json').read_bytes())
 assert not g['complete_physical_domain'] and g['records']==1024 and g['bounded_classes']==1024
 assert (out/'groups'/g['bounded_records']['path']).read_bytes()==(H/'collect-pipeline-final/real30'/old['bounded_records']['path']).read_bytes()
 rejected=[]
 def reject(name,value):
  ap=out/(name+'.json');put(ap,value);r=subprocess.run(command(out/name,ap),capture_output=True,timeout=15);assert r.returncode,name;rejected.append(name)
 v=copy.deepcopy(value);v['campaigns']=v['campaigns'][:1];reject('missing-platform',v)
 v=copy.deepcopy(value);v['campaigns']+=v['campaigns'][:1];reject('repeated-platform',v)
 v=copy.deepcopy(value);v['campaigns'][1]['identity_sha256']=v['campaigns'][0]['identity_sha256'];reject('wrong-identity-binding',v)
 v=copy.deepcopy(value);v['plan_sha256']='0'*64;reject('different-plan',v)
 # An actual source identity, rebound through report and container, still
 # cannot substitute a different algorithm or physical corpus.
 identity=out/'platform-1/identity.json';saved=identity.read_bytes();rpath=out/'platform-1/shard-0001-of-0002.json';savedr=rpath.read_bytes()
 for name,key in [('source-substitution','sources'),('physical-substitution','input_sha256')]:
  ident=json.loads(saved)
  if key=='sources':ident[key]['normalize_pinned.cpp']='0'*64
  else:ident[key]='0'*64
  put(identity,ident);report=json.loads(savedr);report['identity_sha256']=sha(identity);put(rpath,report)
  v=copy.deepcopy(value);v['campaigns'][1]['identity_sha256']=sha(identity);v['campaigns'][1]['reports'][0]['sha256']=sha(rpath);reject(name,v)
  identity.write_bytes(saved);rpath.write_bytes(savedr)
 # Cross-platform range overlap is rejected independently of common total
 # counts: coherently present shard0 as the second platform's report.
 rp0=out/'platform-0/shard-0000-of-0002.json';report=json.loads(rp0.read_bytes());report['identity_sha256']=entries[1]['identity_sha256'];put(rpath,report)
 v=copy.deepcopy(value);v['campaigns'][1]['reports'][0]['sha256']=sha(rpath);reject('overlapping-range-authority',v);rpath.write_bytes(savedr)
 result=dict(schema='d2-unit-native-multiplatform-collection-controls-v1',status='PASS',genuine_native_shards=2,distinct_execution_identities=2,records=1024,bounded_classes=1024,exact_old_single_platform_stream=True,idempotent_resume=True,rejected=rejected,groups_sha256=before,sources={n:sha(H/n)for n in('collect_multiplatform.py','collect.cpp','collect_audit.py','build_collect.py','test_collect_multiplatform.py')})
 put(out/'audit.json',result);print(json.dumps(result))
if __name__=='__main__':main()
