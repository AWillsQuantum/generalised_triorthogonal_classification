"""Exact composition of audited disjoint original-range authorities."""
import argparse,fcntl,hashlib,json,shutil,tempfile,time
from pathlib import Path
from common import arguments,budget,context,packed,publish,run,sha,worker_identity

def main():
 p=argparse.ArgumentParser(description=__doc__);arguments(p)
 p.add_argument('--children',type=Path,nargs='+',required=True);p.add_argument('--children-sha256',required=True)
 p.add_argument('--authority',type=Path,required=True);p.add_argument('--authority-sha256',required=True);p.add_argument('--complete',action='store_true');a=p.parse_args()
 if a.seconds<=0 or a.maximum_temporary_gib<=0 or not 1<=len(a.children)<=512:raise ValueError('Invalid finite union resources')
 started=time.monotonic();deadline=started+a.seconds;index,campaign,identity,old=context(a);n,k=index['n'],index['k']
 if sha(a.authority)!=a.authority_sha256:raise ValueError('Caller-pinned range authority changed')
 authority=json.loads(a.authority.read_bytes());ids=authority['range_ids']
 if authority['index_sha256']!=a.index_sha256 or ids!=sorted(set(ids))or any(i<0 or i>=len(index['ranges'])for i in ids):raise ValueError('Malformed range authority')
 if a.complete and ids!=list(range(len(index['ranges']))):raise ValueError('Incomplete global range authority')
 native=worker_identity(a.worker,a.build_sha256);audit=worker_identity(a.audit_worker,a.audit_build_sha256,True)
 digest=hashlib.sha256();children=[];inputs=[];covered=[];occurrences=total_input=0
 for path in a.children:
  budget(deadline);body=path.read_bytes();digest.update(body);r=json.loads(body)
  if r['schema']=='d2-distributed-compact-leaf-v1':child_identity=r['contract']['identity']
  elif r['schema']=='d2-distributed-compact-union-v1':child_identity=r['identity']
  else:raise ValueError('Unknown child authority schema')
  if child_identity!=identity or sha(path.parent/'union.bin')!=r['union_sha256']or sha(path.parent/'independent.json')!=r['independent_sha256']:raise ValueError('Changed child authority')
  check=json.loads((path.parent/'independent.json').read_bytes())
  if check['status']!='PASS'or check['unique']!=r['unique']or(path.parent/'union.bin').stat().st_size!=r['unique']*identity['record_bytes']:raise ValueError('Malformed independent child evidence')
  covered+=r['range_ids'];occurrences+=r['original_occurrences'];total_input+=(path.parent/'union.bin').stat().st_size;inputs.append(path.parent/'union.bin')
  children.append(dict(schema=r['schema'],manifest_sha256=sha(path),union_sha256=r['union_sha256'],independent_sha256=r['independent_sha256'],unique=r['unique'],range_ids=r['range_ids']))
 if digest.hexdigest()!=a.children_sha256 or sorted(covered)!=ids:raise ValueError('Child range gap/overlap or caller pin differs')
 contract=dict(identity=identity,authority_sha256=a.authority_sha256,children_sha256=a.children_sha256,children=children,native=native,independent=audit,complete_requested=a.complete,combiner_sha256=sha(Path(__file__)))
 name='union-'+hashlib.sha256(packed(contract)).hexdigest()[:20];a.output.mkdir(parents=True,exist_ok=True);a.scratch.mkdir(parents=True,exist_ok=True);target=a.output/name
 lock=(a.output/(name+'.lock')).open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 if target.exists():
  r=json.loads((target/'manifest.json').read_bytes())
  if r['contract']!=contract or sha(target/'union.bin')!=r['union_sha256']or sha(target/'ranks.bin')!=r['ranks_sha256']or sha(target/'independent.json')!=r['independent_sha256']:raise ValueError('Changed immutable union')
  print(json.dumps(dict(reused=True,union=name,sha256=sha(target/'manifest.json'))));return
 required=total_input+(1<<28)
 if required>a.maximum_temporary_gib*2**30 or required>shutil.disk_usage(a.scratch).free or required>shutil.disk_usage(a.output).free:raise ValueError('Insufficient bounded union storage')
 temporary=Path(tempfile.mkdtemp(prefix='.'+name+'-',dir=a.scratch));publication=Path(tempfile.mkdtemp(prefix='.'+name+'-',dir=a.output))
 try:
  output=temporary/'union.bin';result=run(old,[str(a.worker.resolve()),'set-union',str(k+3),str(output),*map(str,inputs)],deadline)
  ranks=temporary/'ranks.bin';checked=run(old,[str(a.audit_worker.resolve()),str(n),str(k),str(output),*map(str,inputs),'--physical','--ranks',str(ranks)],deadline)
  if checked['status']!='PASS'or not checked['physical_checked']or checked['unique']!=result['unique']or checked['occurrences']!=sum(r['unique']for r in children)or ranks.stat().st_size!=result['unique']or output.stat().st_size!=result['unique']*identity['record_bytes']:raise ValueError('Independent composed union differs')
  if a.complete and checked['projective_mass']!=index['expected_child_projective_mass']:raise ValueError('Complete exact projective mass differs')
  for path,child in zip(a.children,children,strict=True):
   budget(deadline)
   if sha(path)!=child['manifest_sha256']or sha(path.parent/'union.bin')!=child['union_sha256']:raise ValueError('Child changed during replay')
  output_sha=sha(output);rank_sha=sha(ranks);shutil.copyfile(output,publication/'union.bin');shutil.copyfile(ranks,publication/'ranks.bin')
  if sha(publication/'union.bin')!=output_sha or sha(publication/'ranks.bin')!=rank_sha:raise ValueError('Publication copy changed')
  publish(publication/'independent.json',packed(checked));evidence=[]
  for i,path in enumerate(a.children):
   destination=publication/f'child-{i:04}';destination.mkdir();shutil.copyfile(path,destination/'manifest.json');shutil.copyfile(path.parent/'independent.json',destination/'independent.json')
   for nested in path.parent.glob('child-*'):
    if nested.is_dir():shutil.copytree(nested,destination/nested.name)
   evidence.append(dict(directory=destination.name,manifest_sha256=sha(destination/'manifest.json'),independent_sha256=sha(destination/'independent.json')))
  record=dict(schema='d2-distributed-compact-union-v1',coverage='complete_original_native_range_union'if a.complete else'partial_original_native_range_union',identity=identity,contract=contract,
              range_ids=ids,original_occurrences=occurrences,unique=result['unique'],union_sha256=output_sha,ranks_sha256=rank_sha,independent_sha256=sha(publication/'independent.json'),children_evidence=evidence,
              projective_mass=checked['projective_mass'],intrinsic_counts=checked['intrinsic_counts'],complete_projective_unit_sector=a.complete,
              parent_audit_sha256=index['parent_ancestry_audit_sha256'],weighted_parent_incidence=sum(index['ranges'][i]['weighted_incidence']for i in ids),elapsed_seconds=time.monotonic()-started,
              scope='Exact union of disjoint original range authorities. Duplicate keys count once with identical Aut. Full census requires the entire range domain and exact parent-incidence mass. Independent source-byte ancestry composition is a separate certificate.')
  budget(deadline);publish(publication/'manifest.json',packed(record));publication.replace(target);print(json.dumps(dict(union=name,unique=result['unique'],complete=a.complete,sha256=sha(target/'manifest.json'))),flush=True)
 finally:
  shutil.rmtree(temporary)
  if publication.exists():shutil.rmtree(publication)
if __name__=='__main__':main()
