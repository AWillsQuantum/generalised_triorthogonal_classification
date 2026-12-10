"""Bounded fan-in exact union of frozen shortened-check native checkpoints.

Intermediate groups can be prepared while enumeration runs. Final publication
requires every original parent packet and the standalone independent validator.
"""
import argparse,hashlib,heapq,io,itertools,json,pathlib,struct,subprocess,time
import zstandard
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
 body=(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
 if p.exists():assert p.read_bytes()==body;return
 t=p.with_name(p.name+'.building');t.write_bytes(body);t.replace(p)
def native_records(campaign,part,identity):
 stem=f"r{part['r']}-{part['first']:09d}-{part['count']:04d}";receipt=campaign/'parts'/(stem+'.receipt.json');path=campaign/'parts'/(stem+'.jsonl.zst');old=read(receipt)
 assert old['schema']=='d2-shortened-check-native-zstd-v1'and old['inputs']==dict(identity_sha256=identity,part=part)and old['codec']=='zstandard'and old['level']==3 and sha(path)==old['compressed_sha256']and path.stat().st_size==old['compressed_bytes']
 digest=hashlib.sha256();size=children=0;previous=None;footer=None
 with path.open('rb')as f,zstandard.ZstdDecompressor().stream_reader(f,read_across_frames=True)as z,io.BufferedReader(z)as stream:
  while line:=stream.readline(1<<20):
   assert line.endswith(b'\n')and footer is None;digest.update(line);size+=len(line);assert size<=old['raw_bytes'];row=json.loads(line)
   if row['kind']=='range_complete':footer=row;continue
   assert row['kind']=='child';values=row['check_rows'];assert len(values)==part['r']and all(type(x)is int and 0<x<1<<34 for x in values);key=struct.pack('>'+str(part['r'])+'Q',*values);assert previous is None or key>previous;previous=key;children+=1;yield key
 assert footer==old['footer']and footer['n']==34 and footer['parent_rank']==part['r']-1 and footer['parent_total']==part['count']and footer['start']==0 and footer['count']==part['count']and footer['children']==children and footer['tested']>=footer['feasible']>=children and size==old['raw_bytes']and digest.hexdigest()==old['native_stdout_sha256']
def binary_records(path,r):
 previous=None
 with path.open('rb')as f:
  while row:=f.read(8*r):
   assert len(row)==8*r and(previous is None or row>previous);previous=row;yield row
def merge(streams,target,r):
 temporary=target.with_suffix('.building');count=0;digest=hashlib.sha256();previous=None
 try:
  with temporary.open('wb')as out:
   for row in heapq.merge(*streams):
    if row==previous:continue
    assert len(row)==8*r and(previous is None or row>previous);out.write(row);digest.update(row);previous=row;count+=1
  if target.exists():assert sha(target)==digest.hexdigest();temporary.unlink()
  else:temporary.replace(target)
  return dict(records=count,sha256=digest.hexdigest(),bytes=count*8*r)
 finally:
  temporary.unlink(missing_ok=True)
  for stream in streams:stream.close()
def main():
 p=argparse.ArgumentParser();
 for x in('input_manifest','campaign','snapshot','output'):p.add_argument('--'+x.replace('_','-'),type=pathlib.Path,required=True)
 p.add_argument('--input-sha256',required=True);p.add_argument('--snapshot-sha256',required=True);p.add_argument('--prepare-only',action='store_true');p.add_argument('--audit-worker',type=pathlib.Path);p.add_argument('--fan-in',type=int,default=64);a=p.parse_args();assert __debug__ and 2<=a.fan_in<=128
 assert sha(a.input_manifest)==a.input_sha256 and sha(a.snapshot/'manifest.json')==a.snapshot_sha256;m=read(a.input_manifest);s=read(a.snapshot/'manifest.json');assert s['input_manifest_sha256']==a.input_sha256
 for name,digest in s['files'].items():assert sha(a.snapshot/name)==digest
 previous=read(a.snapshot/'n33-audit.json');assert previous['passed']and previous['length']==33 and m['previous_audit_sha256']==s['files']['n33-audit.json']and m['source_sha256']==s['files']['prepare.py']
 assert(m['native_worker_sha256'],m['native_build_sha256'])==(s['files']['check-domain-step'],s['files']['check-domain-step.build.json'])
 for item in m['parent_sources'].values():assert item['source_sha256']==previous['receipt_sha256_inventory'][item['source']]
 identity_path=a.campaign/'identity.json';identity=read(identity_path);identity_sha=sha(identity_path);assert identity['schema']=='d2-shortened-check-execution-v1'and identity['manifest_sha256']==a.input_sha256 and identity['native_worker_sha256']==m['native_worker_sha256']and identity['native_build_sha256']==m['native_build_sha256']
 assert identity['sources']=={n:s['files'][n]for n in('run.py','prepare.py','process_control.py','resource_exec.py')};assert m['schema']=='d2-shortened-check-input-v1'and m['n']==34 and m['ranks']==[8,9]and m['complete_parent_domain'];expected={8:0,9:0}
 for i,part in enumerate(m['parts']):assert part['id']==i and part['first']==expected[part['r']]and 0<part['count']<=m['chunk'];expected[part['r']]+=part['count']
 assert expected=={int(r):v['records']for r,v in m['parent_sources'].items()}
 a.output.mkdir(parents=True,exist_ok=True);groups=a.output/'groups';groups.mkdir(exist_ok=True);done={8:[],9:[]};missing=[]
 for r in(8,9):
  parts=[x for x in m['parts']if x['r']==r]
  for number,first in enumerate(range(0,len(parts),a.fan_in)):
   block=parts[first:first+a.fan_in];receipts=[a.campaign/'parts'/f"r{r}-{x['first']:09d}-{x['count']:04d}.receipt.json"for x in block]
   if not all(x.exists()for x in receipts):missing.append(dict(r=r,group=number));continue
   inputs=[dict(part_id=x['id'],receipt_sha256=sha(p))for x,p in zip(block,receipts,strict=True)];path=groups/f'r{r}-{number:04d}.bin';proof=path.with_suffix('.json');binding=dict(input_sha256=a.input_sha256,identity_sha256=identity_sha,parts=inputs,r=r,group=number,fan_in=a.fan_in,source_sha256=sha(pathlib.Path(__file__).resolve()))
   if proof.exists():
    record=read(proof);assert record['inputs']==binding and sha(path)==record['output']['sha256']and path.stat().st_size==record['output']['bytes']
    # Rebuild from the authoritative native streams. Coherently edited derived
    # cache bytes plus a changed cache digest must not become trusted evidence.
    result=merge([native_records(a.campaign,x,identity_sha)for x in block],path,r);assert result==record['output']
   else:
    result=merge([native_records(a.campaign,x,identity_sha)for x in block],path,r);save(proof,dict(schema='d2-shortened-check-union-group-v1',inputs=binding,output=result))
   done[r].append(dict(file=path.name,sha256=sha(path),proof=proof.name,proof_sha256=sha(proof)))
   print(json.dumps(dict(group_complete=True,r=r,group=number)),flush=True)
 if a.prepare_only:print(json.dumps(dict(prepared=sum(map(len,done.values())),missing_groups=missing,complete_rank_claim=False)));return
 assert not missing and a.audit_worker is not None
 audit_build=a.audit_worker.with_suffix('.build.json');build=read(audit_build);assert build['binary_sha256']==sha(a.audit_worker)and build['sources']=={n:sha(H/n)for n in('audit.cpp','build_audit.py')};rank_results={}
 for r in(8,9):
  path=a.output/f'rank-{r:02d}-classes-u64be.bin';result=merge([binary_records(groups/x['file'],r)for x in done[r]],path,r)
  replay=json.loads(subprocess.check_output([str(a.audit_worker.resolve()),str(r),str(path.resolve())],timeout=1800,text=True));assert replay['status']=='PASS'and replay['classes']==result['records'];rank_results[str(r)]=dict(file=path.name,**result,physical_audit=replay,groups=done[r])
 proof=dict(schema='d2-shortened-check-complete-ranks-v1',status='PASS',n=34,complete_ranks=[8,9],scope='All minimum-weight-at-least8 triorthogonal check-space permutation classes, including zero coordinates, at the stated ranks only.',input_manifest_sha256=a.input_sha256,source_snapshot_sha256=a.snapshot_sha256,execution_identity_sha256=identity_sha,native_worker_sha256=m['native_worker_sha256'],native_build_sha256=m['native_build_sha256'],previous_audit_sha256=m['previous_audit_sha256'],parents=m['parent_sources'],rank_results=rank_results,source_sha256=sha(pathlib.Path(__file__).resolve()),independent_validator_sha256=sha(a.audit_worker),independent_build_sha256=sha(audit_build),canonical_key_trust='Pinned unchanged native check-code canonicalizer; exact streamed full-key union and independent mathematical physical checks on every unique class.')
 save(a.output/'census.json',proof);print(json.dumps(dict(status='PASS',ranks={r:x['records']for r,x in rank_results.items()})))
if __name__=='__main__':main()
