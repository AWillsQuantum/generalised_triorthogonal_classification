"""Real fixed-corpus adapter control and coherent scope/provenance faults."""
import copy,hashlib,json,os,pathlib,subprocess,sys
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,a):p.write_text(json.dumps(a)+'\n')
def main():
 out=H/'distributed-validation-final';out.mkdir(exist_ok=False)
 original=D/'baseline/projective_compact_distributed/validation/n16-fixed-v1';pp=original/'q06-fixed.proof.json';ap=D/'verification/projective_distributed/validation-source/n16-v2/fixed-audit.json';physical=original/'q06-logical-u32be.bin';proof=json.loads(pp.read_bytes());audit=json.loads(ap.read_bytes())
 def attempt(name,p,a,allow=False,good=False,raw=None):
  directory=out/name;directory.mkdir();p=copy.deepcopy(p);a=copy.deepcopy(a);put(directory/'proof.json',p);a['proof_sha256']=sha(directory/'proof.json');put(directory/'audit.json',a)
  cmd=[sys.executable,'-B',str(H/'distributed_plan.py'),'--input',str(raw or physical),'--proof',str(directory/'proof.json'),'--proof-sha256',sha(directory/'proof.json'),'--audit',str(directory/'audit.json'),'--audit-sha256',sha(directory/'audit.json'),'--chunk','1','--output',str(directory/'plan.json')]+(['--allow-cohort']if allow else[])
  r=subprocess.run(cmd,text=True,capture_output=True,timeout=10);assert(r.returncode==0)==good,(name,r.stdout,r.stderr)
  return directory
 complete=attempt('complete',proof,audit,good=True)
 # A genuine fully audited corpus may also be admitted with a weaker positive-
 # discovery claim. No omitted-data claim is manufactured in this test.
 partial=copy.deepcopy(proof);pa=copy.deepcopy(audit);partial['complete_projective_unit_sector']=pa['complete_projective_unit_sector']=False;partial['schema']='d2-projective-distributed-fixed-cohort-v1';partial['expected_projective_mass']=None
 attempt('partial-needs-opt-in',partial,pa)
 cohort=attempt('cohort',partial,pa,allow=True,good=True);assert not json.loads((cohort/'plan.json').read_bytes())['complete_physical_domain']
 cases=[]
 p=copy.deepcopy(partial);p['schema']='d2-projective-distributed-fixed-complete-v1';cases.append(('scope-escalation',p,pa))
 p=copy.deepcopy(proof);p['coverage']['range_ids']=p['coverage']['range_ids'][:-1];p['coverage']['range_count']-=1;a=copy.deepcopy(audit);a['range_ids']=p['coverage']['range_ids'];cases.append(('missing-global-range',p,a))
 p=copy.deepcopy(proof);p['logical_records']['sha256']='0'*64;cases.append(('logical-proof-mismatch',p,audit))
 a=copy.deepcopy(audit);a['logical_records_sha256']='0'*64;cases.append(('logical-audit-mismatch',proof,a))
 p=copy.deepcopy(partial);p['expected_projective_mass']=p['projective_mass'];cases.append(('partial-full-mass',p,pa))
 p=copy.deepcopy(proof);p['logical_records']['bytes_per_record']=25;cases.append(('bad-record-size',p,audit))
 p=copy.deepcopy(proof);p['coverage']['range_ids'][0]=-1;a=copy.deepcopy(audit);a['range_ids']=p['coverage']['range_ids'];cases.append(('negative-range',p,a))
 for name,p,a in cases:attempt(name,p,a,allow=True)
 # Frozen native worker and independent checker consume the new plan unchanged.
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs');plan=complete/'plan.json';worker=H/'build-v2/worker';checker=H/'build-v2/audit'
 cmd=[sys.executable,'-B',str(H/'run.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--input',str(physical),'--output',str(out/'campaign'),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(checker),'--audit-build-sha256',sha(checker.with_suffix('.build.json')),'--workers','2','--memory-mib','512','--total-memory-mib','2048','--seconds','30','--native-seconds','10','--local-no-address-cap']
 subprocess.run(cmd,env=env,check=True,capture_output=True,text=True,timeout=40)
 manifest=json.loads((out/'campaign/shard-0000-of-0001.json').read_bytes());assert manifest['complete_assigned_ranges']and manifest['range_ids']==[0,1]
 result=dict(schema='d2-distributed-normalization-plan-control-v1',status='PASS',complete_records=2,cohort_scope_preserved=True,hostile_cases_rejected=['partial-needs-opt-in']+[x[0]for x in cases],frozen_worker_and_audit_pass=True,source_sha256=sha(H/'distributed_plan.py'),test_source_sha256=sha(H/'test_distributed_plan.py'),fixed_proof_sha256=sha(pp),fixed_audit_sha256=sha(ap),complete_plan_sha256=sha(plan),frozen_execution_identity_sha256=sha(out/'campaign/identity.json'),command=cmd)
 put(out/'audit.json',result);print(json.dumps(result))
if __name__=='__main__':main()
