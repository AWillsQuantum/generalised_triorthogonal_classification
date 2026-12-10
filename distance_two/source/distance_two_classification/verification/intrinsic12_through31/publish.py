"""Deterministic, memory-bounded combined q12 frontier; requires an audit pin."""
import argparse,collections,csv,gzip,io,json,pathlib,sys
from audit import D,HERE,sha,read,dump,prior_rows

def expected_rows():
 prior=prior_rows()
 for oid,row in sorted(prior.items()):yield dict(row,output_sector='alternating',witness_source='frontier-through29')
 with (D/'results/unit30-q12-v1/classes.jsonl').open()as stream:
  for line in stream:
   row=json.loads(line)
   if row['dominated_by_prior_n28']:continue
   # The literal full matrix and physical-to-output basis are preserved. A
   # shared optimal column order suffices to reconstruct an execution schedule.
   yield dict(row,output_sector='alternating',witness_source='unit30-q12-v1',column_order_1based=list(range(1,31)),schedule_certificate='unit-width-certificate.json')
 for row in sorted(read(D/'results/rank2-intrinsic12-v1/frontier.json')['protocols'],key=lambda r:r['output_id']):
  yield dict(row,output_sector='nonalternating',witness_source='rank2-intrinsic12-v1')

FIELDS=['output_id','n','N','w','d_Z','intrinsic_k','output_sector','canonicalization','witness_source']
def csv_values(row):return {k:row[k]for k in FIELDS}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit-sha256',required=True);p.add_argument('destination',type=pathlib.Path);a=p.parse_args()
 audit_path=HERE/'audit.json';assert sha(audit_path)==a.audit_sha256;audit=read(audit_path);assert audit['status']=='PASS'and audit['combined_classes']==2901598
 controls=read(HERE/'physical-controls-final.json');assert controls['status']=='PASS'
 assert controls['source_sha256']==sha(HERE/'physical.cpp')and controls['binary_sha256']==sha(HERE/'physical')and controls['control_source_sha256']==sha(HERE/'controls.py')and controls['independent_algebra_source_sha256']==sha(HERE/'audit.py')
 for field in('evidence','source_sha256'):
  for name,h in audit[field].items():assert sha(D/name)==h,name
 dest=a.destination.resolve();assert dest.is_relative_to(D)and not dest.exists();work=dest.with_name(dest.name+'.building');assert not work.exists();work.mkdir()
 counts=collections.Counter();total=0
 with (work/'frontier.jsonl.gz').open('wb')as jf,(work/'frontier.csv.gz').open('wb')as cf,(work/'frontier.csv').open('w',newline='')as plain:
  with gzip.GzipFile(filename='',mode='wb',fileobj=jf,mtime=0,compresslevel=1)as jgz,gzip.GzipFile(filename='',mode='wb',fileobj=cf,mtime=0,compresslevel=1)as cgz:
   text=io.TextIOWrapper(cgz,encoding='utf-8',newline='');writer=csv.DictWriter(plain,fieldnames=FIELDS,lineterminator='\n');compressed=csv.DictWriter(text,fieldnames=FIELDS,lineterminator='\n');writer.writeheader();compressed.writeheader()
   for row in expected_rows():
    jgz.write((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode());v=csv_values(row);writer.writerow(v);compressed.writerow(v);total+=1;counts[(row['output_sector'],row['n'],row['N'],row['w'])]+=1
    if total%500000==0:print(json.dumps(dict(stage='export',rows=total)),flush=True)
   text.flush();text.detach()
 assert total==2901598 and counts=={('alternating',26,13,13):41,('alternating',28,13,13):2904,('alternating',30,13,13):2898554,('nonalternating',30,14,13):99}
 width=D/'results/unit30-q12-v1/width-certificate.json';(work/'unit-width-certificate.json').write_bytes(width.read_bytes())
 # Fresh streamed round trip checks every exported scientific object and CSV
 # cell against the source iterator, and detects loss, duplication or reordering.
 with gzip.open(work/'frontier.jsonl.gz','rt')as jf,gzip.open(work/'frontier.csv.gz','rt',newline='')as cf,(work/'frontier.csv').open(newline='')as plain:
  compressed=csv.DictReader(cf);uncompressed=csv.DictReader(plain);count=0
  for row in expected_rows():
   line=jf.readline();assert line and json.loads(line)==row
   expected={k:str(v)for k,v in csv_values(row).items()};assert next(compressed)==next(uncompressed)==expected;count+=1
  assert not jf.read(1)and next(compressed,None)is None and next(uncompressed,None)is None and count==total
 metadata=dict(schema='d2-intrinsic12-through31-streamed-frontier-v1',exact_distance=2,intrinsic_dimension=12,maximum_input_length=31,minimum_input_length=1,output_equivalence='CNOT+S',minimised_costs=['n','N','w'],complete_for_pareto_in_stated_sector=True,output_classes=total,frontier_triples=total,
  counts=[dict(output_sector=s,n=n,N=N,w=w,classes=c)for(s,n,N,w),c in sorted(counts.items())],prior_classes_preserved=2945,prior_classes_absent_at30_preserved=213,
  finite_identifier_scope=audit['finite_scope'],schema_note='Each gzip JSONL row is a complete physical witness. Earlier and nonalternating rows preserve literal schedules. New unit-check rows include all physical rows, output basis, and shared optimal column order; unit-width-certificate.json proves width13 and the existing extractor reconstructs literal schedules.',
  no_broader_claim='This publication certifies only intrinsic output dimension12 and input length at most31 at exact distance2. It does not assert completion of other intrinsic dimensions or larger lengths.',
  source_audit_sha256=a.audit_sha256)
 dump(work/'metadata.json',metadata)
 files={name:sha(work/name)for name in ['frontier.jsonl.gz','frontier.csv','frontier.csv.gz','unit-width-certificate.json','metadata.json']}
 source={str(p.relative_to(D)):sha(p)for p in [HERE/'publish.py',HERE/'audit.py',HERE/'controls.py',HERE/'physical.cpp',HERE/'physical',HERE/'SCOPE.md',D/'baseline/indexed_domain/json_stream.py']}
 cert=dict(schema='d2-intrinsic12-through31-certification-v1',status='PASS',complete_for_pareto_in_stated_sector=True,exact_distance=2,intrinsic_dimension=12,maximum_input_length=31,output_classes=total,frontier_triples=total,counts=metadata['counts'],prior_classes_absent_at30_preserved=213,files_sha256=files,independent_audit=str(audit_path.relative_to(D)),independent_audit_sha256=a.audit_sha256,source_sha256=source,round_trip_objects=total,round_trip_csv_rows=total,finite_identifier_scope=audit['finite_scope'])
 cert['independent_checker_build_and_controls']=str((HERE/'physical-controls-final.json').relative_to(D));cert['independent_checker_build_and_controls_sha256']=sha(HERE/'physical-controls-final.json')
 dump(work/'certification.json',cert);work.rename(dest);print(json.dumps(dict(status='PASS',output=str(dest),rows=total,certificate_sha256=sha(dest/'certification.json'))),flush=True)
if __name__=='__main__':main()
