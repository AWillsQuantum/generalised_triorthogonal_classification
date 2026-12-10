"""Parallel physical replay of independently pinned source/union certificates.

Each leaf certificate must first have been produced by replay_leaf against its
original native bytes and certified parent slices. This wrapper does not treat
copied producer metadata as a substitute for that independent evidence.
"""
import argparse,hashlib,importlib.util,json,os,signal,subprocess,tempfile,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/'projective_distributed'
ORIGINAL_LEAF_SHA='a3e2d0bd3786dffac7fa6dfea6a06be0d6eda7673f2915f8b32a2dfa22a96079'
ORIGINAL_UNION_SHA='babb75d95b59c9c327d6b48a7abdfe61564dacf6a14db3f994f31d272f992c02'
def sha(path):
 with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(path,expected):
 if sha(path)!=expected:raise ValueError('Caller-pinned or frozen evidence changed: '+str(path))
def authenticate_originals():
 pin(ORIGINAL/'replay_leaf.py',ORIGINAL_LEAF_SHA);pin(ORIGINAL/'replay_union.py',ORIGINAL_UNION_SHA)
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
authenticate_originals()
leaf=module('d2_frozen_source_replay',ORIGINAL/'replay_leaf.py')
parallel_build=module('d2_parallel_audit_build',HERE/'build.py')
budget,interrupt,packed,publish=leaf.budget,leaf.interrupt,leaf.packed,leaf.publish
def original_leaf_sources():
 authenticate_originals();return leaf.sources()
def original_union_sources():
 return dict(**original_leaf_sources(),**{'replay_union.py':ORIGINAL_UNION_SHA})
def sources():
 authenticate_originals()
 return {**{'projective_distributed/'+name:digest for name,digest in original_union_sources().items()},
         **{'projective_parallel/'+name:sha(HERE/name)for name in('replay_union.py','build.py','ordered_physical.hpp')}}
def checker(path,build_pin):
 return parallel_build.checker(path,build_pin)
def run(command,deadline,threads):
 budget(deadline);env=dict(os.environ,D2_AUDIT_THREADS=str(threads));proc=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,env=env)
 try:
  out,err=proc.communicate(timeout=max(.01,deadline-time.monotonic()))
  if proc.returncode:raise ValueError('Independent parallel checker failed: '+err.decode(errors='replace')[-4096:])
  budget(deadline);return json.loads(out)
 finally:
  try:os.killpg(proc.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  except PermissionError:
   if proc.poll()is None:raise
  proc.wait()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in('index','union','inputs','audit_worker','scratch','output'):p.add_argument('--'+key.replace('_','-'),type=Path,required=True)
 for key in('index','union','inputs','audit_build'):p.add_argument('--'+key.replace('_','-')+'-sha256',required=True)
 p.add_argument('--seconds',type=float,default=3600);p.add_argument('--threads',type=int,default=1);p.add_argument('--complete',action='store_true');a=p.parse_args();started=time.monotonic();deadline=started+a.seconds
 if a.seconds<=0 or not 1<=a.threads<=64 or a.output.exists():raise ValueError('Fresh immutable audit, finite budget and 1..64 threads required')
 for s in(signal.SIGTERM,signal.SIGINT):signal.signal(s,interrupt)
 for path,value in((a.index,a.index_sha256),(a.union/'manifest.json',a.union_sha256),(a.inputs,a.inputs_sha256)):pin(path,value)
 index=json.loads(a.index.read_bytes());union=json.loads((a.union/'manifest.json').read_bytes());inputs=json.loads(a.inputs.read_bytes());n,k=index['n'],index['k']
 if index['schema']!='d2-projective-parent-range-index-v1'or union['schema']!='d2-distributed-compact-union-v1'or not 1<=len(inputs)<=512:raise ValueError('Wrong composition schema')
 identity=union['identity']['original']
 if identity['index_sha256']!=a.index_sha256 or identity['representative_rule']!='canonical-full-rref-drop-leading-row-unit-v1'or identity['record_bytes']!=4*(k+3)+16 or identity['key_words']!=k+3:raise ValueError('Wrong union source/representative identity')
 independent=checker(a.audit_worker,a.audit_build_sha256);children=[];covered=[];paths=[];occurrences=0;domain=None
 for item in inputs:
  budget(deadline);mp=Path(item['manifest']);cp=Path(item['certificate']);pin(mp,item['manifest_sha256']);pin(cp,item['certificate_sha256']);manifest=json.loads(mp.read_bytes());cert=json.loads(cp.read_bytes())
  if cert['schema']not in('d2-distributed-independent-source-leaf-v1','d2-distributed-independent-union-v1')or cert['status']!='PASS':raise ValueError('Missing independently audited source authority')
  manifest_field='leaf_sha256'if cert['schema']=='d2-distributed-independent-source-leaf-v1'else'union_manifest_sha256'
  if(cert[manifest_field]!=item['manifest_sha256']or cert['union_sha256']!=manifest['union_sha256']or cert['range_ids']!=manifest['range_ids']or cert['unique']!=manifest['unique']
     or cert['original_occurrences']!=manifest['original_occurrences']or cert['index_sha256']!=a.index_sha256 or(cert['n'],cert['k'])!=(n,k)
     or cert['parent_audit_sha256']!=index['parent_ancestry_audit_sha256']or cert['parent_ledger_sha256']!=index['source']['ledger_sha256']or cert['parent_proof_sha256']!=index['source']['proof_sha256']):raise ValueError('Independent child authority does not bind the producer component')
  if cert['schema']=='d2-distributed-independent-source-leaf-v1'and cert['sources']!=original_leaf_sources():raise ValueError('Unknown independent source-leaf audit implementation')
  if cert['schema']=='d2-distributed-independent-union-v1'and cert['sources']not in(original_union_sources(),sources()):raise ValueError('Unknown independent union audit implementation')
  native=(cert['native_worker_sha256'],cert['native_build_sha256'],cert['campaign_sha256'])
  if domain is None:domain=native
  if domain!=native:raise ValueError('Mixed original canonicalizer/campaign identities')
  ids=cert['range_ids']
  if ids!=sorted(set(ids))or any(i<0 or i>=len(index['ranges'])for i in ids):raise ValueError('Malformed independent child range IDs')
  if cert['selected_parent_mass']!=sum(index['ranges'][i]['mass']for i in ids)or cert['selected_parent_incidence']!=sum(index['ranges'][i]['weighted_incidence']for i in ids):raise ValueError('Independent child incidence differs from pinned original index')
  source=mp.parent/'union.bin';pin(source,cert['union_sha256'])
  if source.stat().st_size!=cert['unique']*(4*(k+3)+16):raise ValueError('Wrong child fixed-record length')
  paths.append(source);covered+=ids;occurrences+=cert['original_occurrences'];children.append(dict(manifest_sha256=item['manifest_sha256'],certificate_sha256=item['certificate_sha256'],union_sha256=cert['union_sha256'],range_ids=ids,unique=cert['unique']))
 ids=sorted(covered)
 if len(ids)!=len(set(ids))or ids!=union['range_ids']:raise ValueError('Independent range authority gap/overlap')
 if a.complete and ids!=list(range(len(index['ranges']))):raise ValueError('Complete claim lacks the entire original range domain')
 if union['complete_projective_unit_sector']!=a.complete or union['original_occurrences']!=occurrences:raise ValueError('Producer completeness/count claim differs')
 if domain!=(identity['domain']['worker_sha256'],identity['domain']['build_sha256'],identity['campaign_sha256']):raise ValueError('Producer and independent native domains differ')
 producer_children=union['contract']['children']
 if[(x['manifest_sha256'],x['union_sha256'],x['range_ids'])for x in producer_children]!=[(x['manifest_sha256'],x['union_sha256'],x['range_ids'])for x in children]:raise ValueError('Producer union inputs differ from independently certified inputs')
 pin(a.union/'union.bin',union['union_sha256']);pin(a.union/'ranks.bin',union['ranks_sha256']);a.scratch.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='.union-replay-',dir=a.scratch)as temporary:
  ranks=Path(temporary)/'ranks.bin';checked=run([str(a.audit_worker.resolve()),str(n),str(k),str((a.union/'union.bin').resolve()),*map(str,paths),'--physical','--ranks',str(ranks)],deadline,a.threads)
  if checked['status']!='PASS'or not checked['physical_checked']or checked['unique']!=union['unique']or checked['projective_mass']!=union['projective_mass']or checked['intrinsic_counts']!=union['intrinsic_counts']or checked['occurrences']!=sum(x['unique']for x in children)or sha(ranks)!=union['ranks_sha256']:raise ValueError('Independent global physical/key/mass/rank replay differs')
  if a.complete and checked['projective_mass']!=index['expected_child_projective_mass']:raise ValueError('Full expected projective mass differs')
 for item,path in zip(inputs,paths,strict=True):pin(Path(item['manifest']),item['manifest_sha256']);pin(Path(item['certificate']),item['certificate_sha256']);pin(path,children[inputs.index(item)]['union_sha256'])
 pin(a.union/'manifest.json',a.union_sha256);pin(a.union/'union.bin',union['union_sha256']);budget(deadline)
 result=dict(schema='d2-distributed-independent-union-v1',status='PASS',scope='Exact disjoint composition of independently source-replayed authorities, full-key/Aut set equality, all physical rows and intrinsic ranks. Canonical key/Aut semantics rely on the pinned separately reviewed native worker.',complete_projective_unit_sector=a.complete,n=n,k=k,index_sha256=a.index_sha256,campaign_sha256=domain[2],union_manifest_sha256=a.union_sha256,inputs_sha256=a.inputs_sha256,parent_audit_sha256=index['parent_ancestry_audit_sha256'],parent_ledger_sha256=index['source']['ledger_sha256'],parent_proof_sha256=index['source']['proof_sha256'],native_worker_sha256=domain[0],native_build_sha256=domain[1],range_ids=ids,children=children,original_occurrences=occurrences,unique=checked['unique'],union_sha256=union['union_sha256'],ranks_sha256=union['ranks_sha256'],projective_mass=checked['projective_mass'],intrinsic_counts=checked['intrinsic_counts'],selected_parent_mass=sum(index['ranges'][i]['mass']for i in ids),selected_parent_incidence=sum(index['ranges'][i]['weighted_incidence']for i in ids),independent_checker=independent,sources=sources(),parallel_execution=dict(threads=a.threads,ordered_physical_replay=True),seconds=time.monotonic()-started)
 publish(a.output,result);print(json.dumps(dict(status='PASS',ranges=len(ids),unique=checked['unique'],complete=a.complete,seconds=result['seconds'])))
if __name__=='__main__':main()
