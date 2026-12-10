"""Resolve audited atomic projective levels independently of whole-H completion."""
import argparse,fcntl,gzip,hashlib,json,os,signal,subprocess,sys,threading,time
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/tensor_bridge'));import bridge
sys.path.insert(0,str(D2/'baseline/staged_production'));from candidate import compute,cached,inputs_for
import process_control
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix
REGISTRY_PINS={'registry-q1-6.json':'528c7ec85928b90555c09b9d13ff1fa4f225e327fef512dffc8d6f7deea94fda','registry-q7-8.json':'ad14437afc83b22f4cc893f1345c2095a6a9920525db21e158c7597b5704506d','registry-q9-10.json':'538d1d1f5f9253439534d4a1bdbdcd4e64a4dd084784e0be914a1f1ff196cca2'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(path,value):
 data=packed(value)
 if path.exists():assert path.read_bytes()==data;return
 path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+f'.tmp-{os.getpid()}-{threading.get_ident()}');tmp.write_bytes(data);tmp.replace(path)
def read(p):return json.loads(p.read_bytes())
def hash_value(v):return hashlib.sha256(packed(v)).hexdigest()
def binding(rawproof,levelsha):return dict(inputs=dict(domain_sha256=rawproof['inputs']['domain_sha256'],worker_sha256=rawproof['inputs']['binary_sha256']),stdout_sha256=levelsha)
def match(rows):
 if not rows:return []
 payload=''.join(' '.join(map(str,r['logical_rows']))+'\n' for r in rows)
 proc=process_control.start([str(bridge.WORKER),'64'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
 try:
  stdout,stderr=proc.communicate(input=payload,timeout=300)
  if proc.returncode:raise RuntimeError(f'Group worker failed:{stderr[-2000:]}')
 finally:
  try:os.killpg(proc.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  proc.wait();process_control.finished(proc)
 results=[json.loads(line) for line in stdout.splitlines()];answers=[]
 for raw,result in zip(rows,results,strict=True):
  q,words,basis=bridge.replay(raw,result);tag=bridge.key(q,words);bridge.check_basis(raw,tag,basis);answers.append((tag,basis))
 return answers

class Resolver:
 def __init__(self,args):
  self.a=args;self.registries={};self.anchors={};self.memo={}
  for name,digest in REGISTRY_PINS.items():
   path=bridge.HERE/name;assert sha(path)==digest
   registry=bridge.verified_registry(path);self.registries[name]=registry
   for tag,anchor in registry['groups'].items():assert tag not in self.anchors;self.anchors[tag]=(name,anchor)
  self.common=dict(schema='d2-explicit-projective-tensor-context-v1',registry_sha256=REGISTRY_PINS,tensor_sha256=sha(args.tensor),tensor_build_sha256=sha(args.tensor.with_suffix('.build.json')),source_sha256={str(p.relative_to(D2)):sha(p) for p in (Path(__file__),bridge.HERE/'bridge.py',D2/'verification/spanning_tensor/prove_groups.py',D2/'baseline/staged_production/candidate.py',D2/'baseline/staged_production/process_control.py')},group_worker_sha256=sha(bridge.WORKER),group_build_sha256=sha(bridge.WORKER.with_suffix('.build.json')))
  assert self.common['tensor_sha256']==read(args.tensor.with_suffix('.build.json'))['binary_sha256']
 def anchor(self,tag,basis,raw,raw_binding,source):
  if tag in self.memo:return self.memo[tag]
  folder=self.a.output/'anchors'/tag;folder.mkdir(parents=True,exist_ok=True);path=folder/'anchor.json'
  with (folder/'lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX)
   if path.exists():
    doc=read(path);assert doc['context']==self.common and doc['tag']==tag
   elif tag in self.anchors:
    name,anchor=self.anchors[tag]
    result={f:anchor[f] for f in ('intrinsic_k','canonicalization','output_words')}
    doc=dict(schema='d2-explicit-legacy-tensor-anchor-v1',kind='verified-registry',context=self.common,tag=tag,registry=name,registry_sha256=REGISTRY_PINS[name],registry_anchor=anchor,result=result)
    publish(path,doc)
   else:
    bridge.check_basis(raw,tag,basis)
    direct=compute(raw,raw_binding,'canonical',folder/'direct-canonical.json',self.a.tensor)
    doc=dict(schema='d2-explicit-legacy-tensor-anchor-v1',kind='direct-legacy-canonicalization',context=self.common,tag=tag,raw=raw,basis=basis,raw_binding=raw_binding,source=source,canonical_cache_sha256=sha(folder/'direct-canonical.json'),result=direct['result'])
    publish(path,doc)
   assert doc['schema']=='d2-explicit-legacy-tensor-anchor-v1'
   if doc['kind']=='verified-registry':
    name,entry=self.anchors[tag];assert doc['registry']==name and doc['registry_sha256']==REGISTRY_PINS[name] and doc['registry_anchor']==entry
    assert doc['result']=={f:entry[f] for f in ('intrinsic_k','canonicalization','output_words')}
   else:
    assert doc['kind']=='direct-legacy-canonicalization';bridge.check_basis(doc['raw'],tag,doc['basis'])
    src=doc['source'];level=D2/src['raw_path'];assert sha(level)==src['raw_sha256'] and sha(D2/src['capture_proof'])==src['capture_proof_sha256']
    original=json.loads(level.read_bytes().splitlines()[src['candidate_index']]);assert original==doc['raw']
    assert sha(folder/'direct-canonical.json')==doc['canonical_cache_sha256']
    direct=cached(folder/'direct-canonical.json',inputs_for(doc['raw'],doc['raw_binding'],'canonical',self.a.tensor));assert direct and direct['result']==doc['result']
   result=(doc['result'],str(path.relative_to(D2)),sha(path));self.memo[tag]=result;return result
 def level(self,item):
  task,path,proof,levelsha,audit_pin=item;idx=task['index'];data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==levelsha
  rows=[json.loads(line) for line in data.splitlines()];census=rows.pop()
  assert census['kind']=='projective_census' and census['nonzero_representatives']==len(rows) and sum(r['orbit_size'] for r in rows)==census['weighted_nonzero']
  assert all(census[f]==task[f] for f in ('n','k','r'))
  identity=dict(context=self.common,task=task,domain_sha256=proof['inputs']['domain_sha256'],raw_sha256=levelsha,capture_proof_sha256=sha(path.with_suffix('.receipt.json')))
  members=self.a.output/'members'/f'task-{idx:08}.json';members.parent.mkdir(parents=True,exist_ok=True)
  if members.exists():
   prior=read(members);assert prior['identity']==identity;answers=prior['members'];assert len(answers)==len(rows)
   for row,(tag,basis) in zip(rows,answers,strict=True):bridge.check_basis(row,tag,basis)
  else:
   answers=[]
   for first in range(0,len(rows),128):answers.extend(match(rows[first:first+128]))
   publish(members,dict(identity=identity,members=answers))
  raw_binding=binding(proof,levelsha);candidates=[];anchor_refs={};width_refs=[]
  for i,(raw,(tag,basis)) in enumerate(zip(rows,answers,strict=True)):
   assert all(raw[f]==task[f] for f in ('n','r','k','check_rows'))
   source=dict(raw_path=str(path.relative_to(D2)),raw_sha256=levelsha,capture_proof=str((path.with_suffix('.receipt.json')).relative_to(D2)),capture_proof_sha256=sha(path.with_suffix('.receipt.json')),candidate_index=i)
   result,ref,digest=self.anchor(tag,basis,raw,raw_binding,source);anchor_refs[tag]=[ref,digest]
   relative=Path('candidate-cache')/task['check_space_id']/f'q{task["k"]:02}'/f'candidate-{i:08}-width.json'
   widthpath=self.a.output/relative
   if self.a.reference and (self.a.reference/relative).exists():widthpath=self.a.reference/relative
   width=compute(raw,raw_binding,'width',widthpath)
   value=dict(raw,kind='candidate',**result,**width['result'])
   q=value['intrinsic_k'];value['output_id']=('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in value['output_words'])
   verify_matrix(value);candidates.append(value);width_refs.append([str(widthpath.relative_to(D2)),sha(widthpath)])
  document=dict(schema='d2-explicit-tensor-projective-level-task-v1',capture_evidence_schema='d2-projective-interval-level-v1',task=task,domain_sha256=proof['inputs']['domain_sha256'],raw_level_sha256=levelsha,capture_proof_sha256=sha(path.with_suffix('.receipt.json')),projective_census=census,candidates=candidates,tensor_basis_evidence=[str(members.relative_to(D2)),sha(members)],tensor_anchor_evidence=anchor_refs,width_evidence=width_refs,context=self.common)
  if self.a.reference:
   reference=self.a.reference/f'projective-task-{idx:06}.json'
   if reference.exists():
    old=read(reference);assert old['task']==task and old['candidates']==candidates and old['projective_census']==census
  dest=self.a.output/f'bridge-task-{idx:08}.json';publish(dest,document)
  return idx,sha(dest),len(rows)

def inventory(a):
 assert sha(a.audit)==a.audit_sha256;report=read(a.audit)
 assert report['schema']=='d2-independent-projective-n30-level-audit-v1' and report['status']=='PASS'
 assert report['source_sha256']==sha(D2/'verification/projective_nonunit/audit30_levels.py') and report['physical_verifier_sha256']==sha(D2/'verification/projective_nonunit/audit30_raw.py')
 assert sha(a.lane)==report['lane_sha256']
 for path,digest in report['lane_ancestry_sha256'].items():assert sha(D2/path)==digest
 lane=read(a.lane);expected={t['index']:t for g in lane['groups']for t in g['tasks']};out=[];deferred=[]
 assert set(map(int,report['tasks']))|set(report['missing_tasks'])==set(expected) and not(set(map(int,report['tasks']))&set(report['missing_tasks']))
 for idx,entry in report['tasks'].items():
  task=entry['task'];assert task==expected[int(idx)]
  path=D2/entry['raw_path'];receipt=read(path.with_suffix('.receipt.json'))
  assert sha(path)==entry['raw_sha256']==receipt['stdout_sha256'] and sha(path.with_suffix('.receipt.json'))==entry['capture_receipt_sha256']
  assert receipt['schema']=='d2-projective-interval-level-v1' and receipt['k']==task['k'] and receipt['inputs']['target_k']==entry['target_k']
  values=[json.loads(line)for line in path.open()];assert values[-1]==receipt['projective_census'] and len(values)-1==entry['candidates']
  if any(v['intrinsic_k']>a.maximum_intrinsic for v in values[:-1]):deferred.append(task['index']);continue
  out.append((task,path,receipt,entry['raw_sha256'],a.audit_sha256))
 assert len(out)+len(deferred)==report['verified_retained_tasks']
 return out,deferred,report

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('lane','audit','output'):p.add_argument(name,type=Path)
 p.add_argument('--audit-sha256',required=True);p.add_argument('--reference',type=Path)
 p.add_argument('--tensor',type=Path,default=D2/'baseline/length30_31/build-local/tensor-worker-length31')
 p.add_argument('--workers',type=int,default=2);p.add_argument('--maximum-intrinsic',type=int,default=10);p.add_argument('--seconds',type=int,default=3600)
 a=p.parse_args();assert __debug__ and a.workers>0 and 1<=a.maximum_intrinsic<=10
 for name in ('lane','audit','output','tensor'):setattr(a,name,getattr(a,name).resolve())
 if a.reference:a.reference=a.reference.resolve()
 a.output.mkdir(parents=True,exist_ok=True);process_control.install_handlers();signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.alarm(a.seconds)
 work,deferred,audit=inventory(a);resolver=Resolver(a);results=[]
 with ThreadPoolExecutor(max_workers=a.workers) as pool:
  iterator=iter(work);pending=set();exhausted=False
  try:
   while pending or not exhausted:
    while not exhausted and len(pending)<2*a.workers:
     item=next(iterator,None)
     if item is None:exhausted=True
     else:pending.add(pool.submit(resolver.level,item))
    if not pending:continue
    completed,pending=wait(pending,return_when=FIRST_COMPLETED)
    for future in completed:
     results.append(future.result())
     if len(results)%100==0:print(json.dumps(dict(tasks=len(results),total=len(work))),flush=True)
  except BaseException as error:
   print(f'Fatal bridge error: {error}',file=sys.stderr,flush=True)
   for future in pending:future.cancel()
   os.kill(os.getpid(),signal.SIGTERM)
   raise
 results.sort()
 signal.alarm(0)
 report=dict(schema='d2-explicit-projective-n30-level-resolution-v1',status='PASS',context=resolver.common,lane_sha256=sha(a.lane),audit_sha256=a.audit_sha256,raw_audited_tasks=audit['verified_retained_tasks'],missing_raw_tasks=audit['missing_tasks'],deferred_tasks=deferred,resolved_tasks=len(results),resolved_candidates=sum(c for _,_,c in results),receipts={str(i):dict(sha256=h,candidates=c) for i,h,c in results},reference_root=str(a.reference) if a.reference else None)
 target=a.output/('publication-'+hash_value(report)[:16]+'.json');publish(target,report);print(json.dumps(dict(publication=str(target),resolved_tasks=len(results),resolved_candidates=report['resolved_candidates'],deferred=deferred)),flush=True)
if __name__=='__main__':main()
