"""Exercise the actual node-copy routine and unchanged full n16 union/ancestry."""
import ast,hashlib,json,os,subprocess,sys,threading,time
from pathlib import Path
H=Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def change(c,k,v):c[c.index(k)+1]=str(v)
def main():
 out=H/'local-validation-v1';out.mkdir(exist_ok=False);local=out/'local';local.mkdir();source=H/'finish_local.py';tree=ast.parse(source.read_text());function=next(n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name=='copy_bound');space=dict(stop=threading.Event(),deadline=time.monotonic()+120,local=local,mapping=[],time=time,hashlib=hashlib)
 exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec'),space);copy=space['copy_bound']
 original=D/'verification/projective_distributed/validation-source/n16-v2';inputs=read(original/'inputs.json');mapped=[];children=[]
 for i,item in enumerate(inputs):
  src=Path(item['manifest']).parent;dst=local/f'child-{i:04}';dst.mkdir();m=read(src/'manifest.json')
  for name,pin in [('manifest.json',item['manifest_sha256']),('union.bin',m['union_sha256']),('independent.json',m['independent_sha256'])]:copy(src/name,dst/name,pin)
  copy(Path(item['certificate']),dst/'ancestry.json',item['certificate_sha256']);children.append(dst/'manifest.json');mapped.append(dict(manifest=str((dst/'manifest.json').resolve()),manifest_sha256=item['manifest_sha256'],certificate=str((dst/'ancestry.json').resolve()),certificate_sha256=item['certificate_sha256']))
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs',D2_AUDIT_THREADS='4');env.pop('SLURM_CPUS_PER_TASK',None);calls=[]
 def run(cmd):
  cmd=list(map(str,cmd));r=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=60);calls.append(dict(command=cmd,returncode=r.returncode,stdout=r.stdout,stderr=r.stderr));assert r.returncode==0,calls[-1];return json.loads(r.stdout.splitlines()[-1])
 auditor=D/'verification/projective_parallel/build/audit';cmd=read(H/'validation/n16-complete-v2/audit.json')['command'];cmd[5]=str((local/'published').resolve());change(cmd,'--scratch',(local/'tmp').resolve());change(cmd,'--audit-worker',auditor.resolve());change(cmd,'--audit-build-sha256',sha(auditor.with_suffix('.build.json')));first=cmd.index('--children')+1;last=cmd.index('--children-sha256');cmd[first:last]=[str(p.resolve())for p in children];result=run(cmd);union=local/'published'/result['union'];old=Path(read(original/'commands.json')[-1][read(original/'commands.json')[-1].index('--union')+1]);assert(union/'union.bin').read_bytes()==(old/'union.bin').read_bytes();assert(union/'ranks.bin').read_bytes()==(old/'ranks.bin').read_bytes()
 ip=local/'inputs.json';ip.write_text(json.dumps(mapped)+'\n');cmd=read(original/'commands.json')[-1];cmd[2]=str((D/'verification/projective_parallel/replay_union.py').resolve());change(cmd,'--union',union.resolve());change(cmd,'--union-sha256',sha(union/'manifest.json'));change(cmd,'--inputs',ip.resolve());change(cmd,'--inputs-sha256',sha(ip));change(cmd,'--audit-worker',auditor.resolve());change(cmd,'--audit-build-sha256',sha(auditor.with_suffix('.build.json')));change(cmd,'--output',(local/'ancestry.json').resolve());change(cmd,'--scratch',(local/'tmp').resolve());cmd+=['--threads','4'];run(cmd)
 expected=read(original/'union-audit.json');actual=read(local/'ancestry.json');fields=['unique','range_ids','projective_mass','intrinsic_counts','ranks_sha256','original_occurrences','complete_projective_unit_sector'];assert all(actual[f]==expected[f]for f in fields)
 sealed=out/'sealed';sealed.mkdir()
 for p in union.rglob('*'):
  if p.is_file():copy(p,sealed/p.relative_to(union),sha(p))
 assert(sealed/'union.bin').read_bytes()==(old/'union.bin').read_bytes();rejected=[]
 for name,pin in [('wrong-source-pin','0'*64)]:
  try:copy(old/'union.bin',local/(name+'.bin'),pin)
  except ValueError:rejected.append(name)
  else:raise AssertionError('Accepted wrong pin')
 space['stop'].set()
 try:copy(old/'union.bin',local/'interrupted.bin',sha(old/'union.bin'))
 except TimeoutError:rejected.append('interrupted-copy')
 else:raise AssertionError('Ignored interrupt')
 space['stop'].clear();space['deadline']=time.monotonic()-1
 try:copy(old/'union.bin',local/'expired.bin',sha(old/'union.bin'))
 except TimeoutError:rejected.append('expired-copy')
 else:raise AssertionError('Ignored deadline')
 receipt=dict(status='PASS',scope='Genuine complete n16q6 copy/union/parallel ancestry/copy-back, using the AST-extracted actual production copy routine. Cluster orchestration is separately source-reviewed.',source_sha256=sha(source),test_sha256=sha(Path(__file__)),canonical_bytes_exact=True,rank_bytes_exact=True,science_fields_exact=fields,rejected=rejected,calls=calls,mapping=space['mapping']);(out/'audit.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({k:v for k,v in receipt.items()if k not in('calls','mapping')}))
if __name__=='__main__':main()
