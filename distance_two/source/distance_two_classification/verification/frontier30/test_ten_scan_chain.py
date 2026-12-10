"""Real-key nested differences and small chain/frozen-check controls, without sector admission."""
import argparse,ast,copy,hashlib,importlib.util,json,sys
from pathlib import Path
H=Path(__file__).resolve().parent;D=H.parents[1];CAT=D/'verification/alternating_catalog10'
sys.path.insert(0,str(CAT))
from partition_compact import partition
from ten_scan_chain import links,frozen_sources,sha

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);frozen_sources()
 def need(ok,message):
  if not ok:raise AssertionError(message)
 source=D/'data/unit30-q11-compact-pm62920946/union.bin'
 with source.open('rb')as f:raw=f.read(1024*72)
 rows=[raw[i:i+72]for i in range(0,len(raw),72)];assert len(rows)==1024 and all(rows[i][:56]<rows[i+1][:56]for i in range(1023))
 parent_pin='a'*64;record=[];previous=None;proofs=[];selected=[]
 for i,count in enumerate((256,768,1024)):
  folder=a.output/f'physical-difference-{i}';folder.mkdir();old=0 if previous is None else previous['unique'];parts=partition(iter(rows[:count]),iter(rows[:old]),count,128,folder)
  actual=b''.join((folder/r['name']).read_bytes()for r in parts);expected=b''.join(r[12:56]for r in rows[old:count]);assert actual==expected;selected.extend(rows[old:count])
  meta=dict(type='d2-distributed-compact-union-v1',coverage='complete_original_native_range_union'if i==2 else'partial_original_native_range_union',physical_checked=True,manifest_sha256=str(i+1)*64,union_sha256=hashlib.sha256(b''.join(rows[:count])).hexdigest(),unique=count,range_ids=list(range(i+1)))
  anc=dict(schema='d2-distributed-independent-union-v1',status='PASS',n=30,k=11,parent_audit_sha256=parent_pin,union_manifest_sha256=meta['manifest_sha256'],union_sha256=meta['union_sha256'],unique=count,range_ids=meta['range_ids'],projective_mass=count*100,complete_projective_unit_sector=i==2,index_sha256='b'*64,campaign_sha256='c'*64,native_worker_sha256='d'*64,native_build_sha256='e'*64,parent_ledger_sha256='f'*64,parent_proof_sha256='0'*64)
  part=dict(schema='d2-length30-compact-restriction-parts-v1',source=meta,excluded_cohort=previous,parents_in_parts=count-old,parents_in_cohort=old,parts=parts)
  audit=dict(status='PASS',covered=count,remaining=count-old,excluded=old,partition_parts=len(parts))
  scan=dict(status='PASS',complete_partition=True,sample=count-old,excluded_parents=old,hyperplanes=2047*(count-old))
  record.append(dict(partition=part,partition_audit=audit,scan=scan,ancestry=anc));previous=meta
  proofs.append(dict(source_records=count,excluded_records=old,selected_records=count-old,exact_projection_sha256=hashlib.sha256(actual).hexdigest()))
 assert selected==rows
 closure=links(record,[0,1,2],parent_pin);assert closure['physical_parents']==1024 and [x['scanned_unique']for x in closure['stages']]==[256,512,256]
 rejected=[]
 def bad(name,mutate):
  r=copy.deepcopy(record);mutate(r)
  try:links(r,[0,1,2],parent_pin)
  except(ValueError,KeyError):rejected.append(name)
  else:raise AssertionError('Accepted '+name)
 bad('missing-first',lambda r:r.pop(0))
 bad('missing-intermediate',lambda r:r.pop(1))
 bad('duplicate-intermediate',lambda r:r.insert(2,copy.deepcopy(r[1])))
 bad('wrong-excluded-source',lambda r:r[2]['partition']['excluded_cohort'].update(union_sha256='9'*64))
 bad('wrong-source-ancestry',lambda r:r[1]['ancestry'].update(union_sha256='8'*64))
 bad('different-parent-ledger',lambda r:r[1]['ancestry'].update(parent_ledger_sha256='7'*64))
 bad('different-native-identity',lambda r:r[1]['ancestry'].update(native_worker_sha256='6'*64))
 bad('final-range-gap',lambda r:r[2]['ancestry'].update(range_ids=[0,1]))
 bad('partial-final-ancestry',lambda r:r[2]['ancestry'].update(complete_projective_unit_sector=False))
 bad('incomplete-scan',lambda r:r[1]['scan'].update(complete_partition=False))
 bad('duplicate-parent-count',lambda r:r[1]['scan'].update(sample=513,hyperplanes=2047*513))
 bad('wrong-independent-partition',lambda r:r[1]['partition_audit'].update(excluded=255))
 bad('wrong-part-count',lambda r:r[1]['partition']['parts'][0].update(parents=100))
 # Preserve the frozen old scientific check_scan function and all witness/verdict checks exactly.
 old=(H/'seal_ten.py').read_text();new=(H/'seal_ten_chain.py').read_text()
 def nested(text):
  return next(n for n in ast.walk(ast.parse(text))if isinstance(n,ast.FunctionDef)and n.name=='check_scan')
 assert ast.dump(nested(old),include_attributes=False)==ast.dump(nested(new),include_attributes=False)
 for start,stop in [('    base=read(a.base_bounds','    all_found=set()'),('    public=read(a.positives','    a.destination.parent.mkdir')]:
  assert old[old.index(start):old.index(stop)]==new[new.index(start):new.index(stop)]
 result=dict(schema='d2-ten-nested-scan-closure-controls-v1',status='PASS',scope='Only small chain/projection controls. Synthetic ancestry metadata is held in memory and is never a production certificate; no complete q10 sector is admitted.',real_input_records=1024,real_input_slice_sha256=hashlib.sha256(raw).hexdigest(),partition_source_sha256=sha(CAT/'partition_compact.py'),differences=proofs,exact_disjoint_union=True,small_final_range_domain=[0,1,2],rejected=rejected,frozen_old_scan_witness_bounds_verdict_checks_unchanged=True,sources={p.name:sha(p)for p in [H/'ten_scan_chain.py',H/'seal_ten_chain.py',H/'seal_ten.py',Path(__file__)]})
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
