"""Finite Mac lane15 using unchanged official plan, worker and independent replay."""
import hashlib,json,os,pathlib,subprocess,sys,tempfile,time
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 started=time.monotonic();source=D2/'staging/unit11-full-19deb712f65600ed';manifest=source/'manifest.json';assert sha(manifest)=='19deb712f65600ed91b548473b139f36e86d6f67cf330d21fd39b1080b7b4f58'
 for name,pin in json.loads(manifest.read_bytes())['sources'].items():assert sha(source/name)==pin
 handoff=D2/'cluster/unit11-full-local-handoff.json';claim=json.loads(handoff.read_bytes());assert claim['job_id']==32417439 and claim['shard']==15 and claim['shards']==16 and claim['state']=='CANCELLED'and claim['was_pending']is True
 out=D2/'results/laptop/unit11-full-19deb712f65600ed-07a8e90c4843-M15';out.mkdir(parents=True,exist_ok=True);raw=D2/'data/unit30-q11-complete/q11-logical-u32be.bin';proof=D2/'results/engaging/unit30-q11-fixed-complete/q11-fixed.proof.json';audit=D2/'results/engaging/fixed-stage-19dc1857e016a178/fixed-audit-2707956.json'
 proofpin='07a8e90c4843b1492257c74b275360b83dab67c426993f73ffa7df79acf8e211';auditpin='148e49a7dcefa5794a7f7e4653f9fb0ab860496660bc59920e0a3a1525895682';assert sha(proof)==proofpin and sha(audit)==auditpin
 def run(cmd):subprocess.run([sys.executable,'-B',*map(str,cmd)],check=True,timeout=300)
 with tempfile.TemporaryDirectory(prefix='.plan-replay-',dir=out)as t:
  t=pathlib.Path(t);base=t/'base.json';middle=t/'middle.json';final=t/'plan.json'
  run([source/'distributed_plan.py','--input',raw,'--proof',proof,'--proof-sha256',proofpin,'--audit',audit,'--audit-sha256',auditpin,'--chunk',16384,'--output',base])
  run([source/'refine_plan_v2.py','--base',base,'--base-sha256',sha(base),'--input',raw,'--head-records',262144,'--head-chunk',1024,'--tail-records',262144,'--tail-chunk',1024,'--output',middle])
  run([source/'refine_plan_v2.py','--base',middle,'--base-sha256',sha(middle),'--input',raw,'--head-records',0,'--head-chunk',1024,'--tail-records',16384,'--tail-chunk',128,'--output',final])
  plan=out/'plan.json'
  if plan.exists():assert plan.read_bytes()==final.read_bytes()
  else:os.link(final,plan)
 worker=H/'build-v2/worker';check=H/'build-v2/audit';cmd=[sys.executable,'-B',str(source/'run.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--input',str(raw),'--output',str(out/'normalization'),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(check),'--audit-build-sha256',sha(check.with_suffix('.build.json')),'--workers','4','--shards','16','--shard','15','--memory-mib','3072','--total-memory-mib','14336','--seconds','7100','--native-seconds','900','--local-no-address-cap']
 receipt=dict(schema='d2-unit11-local-official-lane-execution-v1',source_sha256=sha(pathlib.Path(__file__)),source_manifest_sha256=sha(manifest),handoff_sha256=sha(handoff),plan_sha256=sha(plan),proof_sha256=proofpin,audit_sha256=auditpin,command=cmd,preparation_seconds=time.monotonic()-started,address_space_enforced=False,scope='Only modulo16 lane15. Every range independently replayed; final collection and full sector gate remain mandatory.')
 (out/f'execution-start-{time.time_ns()}.json').write_text(json.dumps(receipt,indent=2)+'\n');os.environ['DYLD_LIBRARY_PATH']='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs';os.execv(sys.executable,cmd)
if __name__=='__main__':main()
