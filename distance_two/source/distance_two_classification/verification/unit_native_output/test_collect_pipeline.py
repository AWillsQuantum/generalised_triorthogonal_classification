"""Receipt-backed real-case grouping, resume and coherent cache fault controls."""
import copy,hashlib,json,pathlib,shutil,subprocess,sys
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,a):p.write_text(json.dumps(a,sort_keys=True,separators=(',',':'))+'\n')
def main():
 out=H/'collect-pipeline-final';out.mkdir(exist_ok=False);w=H/'collect-build/collect';records=[]
 def command(plan,campaign,reports,destination,seconds='30'):
  return[sys.executable,'-B',str(H/'collect.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--campaign',str(campaign),'--identity-sha256',sha(campaign/'identity.json'),'--reports',str(reports),'--reports-sha256',sha(reports),'--worker',str(w),'--build-sha256',sha(w.with_suffix('.build.json')),'--output',str(destination),'--fan-in','2','--seconds',seconds]
 controls=[('n16',H/'distributed-validation-final/complete/plan.json',H/'distributed-validation-final/campaign',H/'collect-n16-reports.json',2,1),('real30',H/'pilot-plan.json',H/'collect-real30-control',H/'collect-real30-reports.json',1024,1024)]
 for name,plan,campaign,reports,count,classes in controls:
  destination=out/name;cmd=command(plan,campaign,reports,destination);subprocess.run(cmd,check=True,capture_output=True);before=sha(destination/'groups.json');subprocess.run(cmd,check=True,capture_output=True);assert sha(destination/'groups.json')==before;g=json.loads((destination/'groups.json').read_bytes());assert(g['records'],g['bounded_classes'])==(count,classes);records.append(dict(case=name,records=count,classes=classes,groups_sha256=before))
 _,plan,campaign,reports,_,_=controls[1];faults=[]
 def reject(name,destination,campaign=campaign,reports=reports,seconds='30'):
  r=subprocess.run(command(plan,campaign,reports,destination,seconds),text=True,capture_output=True,timeout=20);assert r.returncode,(name,r.stdout);faults.append(name)
 # Rebind local cache metadata coherently: original completed normalization
 # receipts remain the source authority, so these must still be rejected.
 for name,kind in [('leaf-minimum-index','leaf'),('union-minimum-index','union')]:
  destination=out/name;shutil.copytree(out/'real30',destination);target=sorted(destination.glob('leaf-*'if kind=='leaf'else'merge-*'))[0];bp=target/'bounded.bin';b=bytearray(bp.read_bytes());b[39]^=1;bp.write_bytes(b);rp=target/'receipt.json';r=json.loads(rp.read_bytes());r['bounded_sha256']=sha(bp);put(rp,r);reject(name,destination)
 destination=out/'source-receipt-rebound';clone=out/'changed-campaign';shutil.copytree(campaign,clone);rp=clone/'chunks/000000000.json';r=json.loads(rp.read_bytes());r['independent_replay']['bounded']-=1;put(rp,r);reject('source-receipt-rebound',destination,campaign=clone)
 incomplete=out/'missing-report.json';put(incomplete,[]);reject('missing-completed-report',out/'missing-report',reports=incomplete)
 reject('finite-deadline',out/'deadline',seconds='.000001');assert not(out/'deadline/groups.json').exists()
 # Independent extraction and union checker must catch a corrupted key even
 # if the claimed cardinality and all container lengths remain unchanged.
 import collect_audit
 source=out/'real30';g=json.loads((source/'groups.json').read_bytes());final=source/g['bounded_records']['path'];b=bytearray(final.read_bytes());b[0]^=1;tamper=out/'false-key.bin';tamper.write_bytes(b)
 try:collect_audit.union(tamper,[p/'bounded.bin'for p in sorted(source.glob('leaf-*'))])
 except ValueError:faults.append('same-cardinality-false-key')
 else:raise AssertionError('Wrong full key accepted')
 result=dict(schema='d2-native-output-collection-pipeline-controls-v1',status='PASS',cases=records,idempotent_resume=True,hostile_cases_rejected=faults,sources={n:sha(H/n)for n in('collect.cpp','build_collect.py','collect.py','collect_audit.py','test_collect_pipeline.py')},native_build_sha256=sha(w.with_suffix('.build.json')),primitive_controls_sha256=sha(H/'collect-validation/audit.json'),scope='Exact extraction/grouping only, inheriting externally pinned audited physical normalization and preserving complete/cohort scope.')
 put(out/'audit.json',result);print(json.dumps(result))
if __name__=='__main__':main()
