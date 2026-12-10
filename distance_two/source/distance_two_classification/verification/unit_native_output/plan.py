"""Publish exact fixed-width ranges from a pinned complete census or explicit pilot."""
import argparse,hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=pathlib.Path,required=True);p.add_argument('--proof',type=pathlib.Path,required=True);p.add_argument('--proof-sha256',required=True);p.add_argument('--audit',type=pathlib.Path);p.add_argument('--audit-sha256');p.add_argument('--pilot',action='store_true');p.add_argument('--chunk',type=int,default=4096);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
 assert __debug__ and 1<=a.chunk<=65536 and not a.output.exists() and sha(a.proof)==a.proof_sha256
 proof=json.loads(a.proof.read_bytes());n,k=proof['n'],proof['k'];assert 8<=n<=30 and n%2==0 and 1<=k<=min(11,n//2-1)
 if a.pilot:
  assert a.audit is None and proof['schema']=='d2-projective-canonical-pilot-v1'
  digest=proof['files'][a.input.name];count=a.input.stat().st_size//(4*k);scope='Explicit pilot records only; no complete physical census or output classification claimed.';audit_sha=None
 else:
  assert a.audit is not None and sha(a.audit)==a.audit_sha256
  audit=json.loads(a.audit.read_bytes());assert proof['schema']=='d2-projective-descent-canonical-key-complete-v1'
  assert audit['schema']=='d2-projective-compact-independent-ancestry-v1' and audit['status']=='PASS' and (audit['n'],audit['k'])==(n,k) and audit['producer_proof_sha256']==a.proof_sha256
  logical=proof['logical_records'];assert logical['file']==a.input.name and logical['bytes_per_record']==4*k and logical['encoding']=='big-endian uint32 logical row masks in canonical-key order'
  count=logical['records'];digest=logical['sha256'];assert audit['outputs'][a.input.name]==digest and proof['projective_orbits']==count and audit['census']['projective_representatives']==count
  scope='All projective unit-check physical flags, including zero and degenerate outputs; normalization is not yet a classification or Pareto certificate.';audit_sha=a.audit_sha256
 assert a.input.stat().st_size==4*k*count
 entire=hashlib.sha256();ranges=[]
 with a.input.open('rb')as f:
  for first in range(0,count,a.chunk):
   number=min(a.chunk,count-first);body=f.read(number*4*k);assert len(body)==number*4*k;entire.update(body);ranges.append(dict(first=first,count=number,sha256=hashlib.sha256(body).hexdigest()))
  assert not f.read(1)
 assert entire.hexdigest()==digest
 plan=dict(schema='d2-unit-native-normalization-plan-v1',scope=scope,complete_physical_domain=not a.pilot,n=n,k=k,records=count,bytes_per_input_record=4*k,input_sha256=digest,producer_proof_sha256=a.proof_sha256,independent_ancestry_sha256=audit_sha,chunk=a.chunk,ranges=ranges,plan_source_sha256=sha(pathlib.Path(__file__).resolve()))
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(plan,sort_keys=True,separators=(',',':'))+'\n');print(json.dumps(dict(ranges=len(ranges),records=count,plan_sha256=sha(a.output),complete_physical_domain=not a.pilot)))
if __name__=='__main__':main()
