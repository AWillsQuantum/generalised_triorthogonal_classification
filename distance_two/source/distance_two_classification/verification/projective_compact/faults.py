"""Adversarial independent-union controls; never modifies frozen producer evidence."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);faults=[]
 native=HERE/'build-v2/audit';fixture=BASE/'baseline/projective_compact/validation/final-v1';source=fixture/'n16-q6.bin';empty=a.output/'empty.bin';empty.write_bytes(b'');bad=a.output/'bad.bin'
 def rejected(command):
  r=subprocess.run(list(map(str,command)),capture_output=True,timeout=30)
  assert r.returncode,(command,r.stdout,r.stderr)
 for kind in('missing_origin','weight_conflict','malformed_physical','memory_bound'):
  unique=source;inp=source;limit=100
  if kind=='missing_origin':inp=empty
  elif kind=='weight_conflict':
   b=bytearray(source.read_bytes());b[51]^=1;bad.write_bytes(b);inp=bad
  elif kind=='malformed_physical':
   b=bytearray(source.read_bytes());b[8]^=1;bad.write_bytes(b);unique=inp=bad
  else:limit=1
  rejected([native,16,6,0,1,limit,unique,inp]);faults.append(kind)
 compact=fixture/'pipeline';cf=BASE/'baseline/projective_compressed/validation/final-v1';ancestry=BASE/'verification/selfdual_descent/projective-chain16-q6-audit.json';parent=BASE/'baseline/projective_descent/validation/n16/q07-ledger.jsonl'
 original_audits=HERE/'validation/n16-v2';audit_hash=hashlib.sha256()
 for name in[f'partition-{i:03}.json'for i in range(2)]+[f'bucket-{i:03}.json'for i in range(4)]:audit_hash.update((original_audits/name).read_bytes())
 for kind in('coherent_raw_rebinding','coherent_logical_rebinding','coherent_top_census_rebinding','rank_sidecar','missing_coverage'):
  folder=a.output/kind;shutil.copytree(compact,folder/'compact');shutil.copytree(original_audits,folder/'audits');copy=folder/'compact';proof=copy/'q06-ledger.proof.json';value=json.loads(proof.read_bytes())
  if kind=='coherent_raw_rebinding':
   raw=copy/'q06-raw.jsonl';rows=[json.loads(x)for x in raw.read_bytes().splitlines()];rows[0]['logical_rows'][0]^=1;raw.write_text(''.join(json.dumps(x)+'\n'for x in rows));value['raw_sha256']=sha(raw)
  elif kind=='coherent_logical_rebinding':
   logical=copy/'q06-logical-u32be.bin';b=bytearray(logical.read_bytes());b[3]^=1;logical.write_bytes(b);value['logical_records']['sha256']=sha(logical)
  elif kind=='coherent_top_census_rebinding':value['projective_orbits']+=1
  elif kind=='rank_sidecar':
   rp=folder/'audits/bucket-000-ranks.bin';b=bytearray(rp.read_bytes());b[0]=0;rp.write_bytes(b)
  else:(folder/'audits/partition-001.json').unlink()
  proof.write_text(json.dumps(value)+'\n');target=folder/'rejected-audit.json'
  cmd=[sys.executable,'-B',HERE/'verify.py','final','--index',cf/'index.json','--index-sha256',sha(cf/'index.json'),'--compact',copy,'--partitions-sha256',sha(copy/'partitions.json'),
   '--parent',parent,'--parent-audit',ancestry,'--parent-audit-sha256',sha(ancestry),'--audits',folder/'audits','--audit-set-sha256',audit_hash.hexdigest(),'--producer-proof-sha256',sha(proof),'--output',target]
  rejected(cmd);assert not target.exists();faults.append(kind)
 altered=a.output/'coherent_partition';shutil.copytree(compact/'partition-000',altered);manifest=altered/'manifest.json';m=json.loads(manifest.read_bytes());entry=m['buckets'][0];binary=altered/entry['file'];b=bytearray(binary.read_bytes());b[8]^=1;binary.write_bytes(b);entry['sha256']=sha(binary);manifest.write_text(json.dumps(m)+'\n');target=a.output/'rejected-partition-audit.json'
 rejected([sys.executable,'-B',HERE/'replay_partition.py','--index',cf/'index.json','--index-sha256',sha(cf/'index.json'),'--campaign',cf/'campaign','--campaign-sha256',sha(cf/'campaign/campaign.json'),
  '--parent',parent,'--partition',altered,'--partition-sha256',sha(manifest),'--parent-audit',ancestry,'--parent-audit-sha256',sha(ancestry),'--native-worker',BASE/'baseline/projective_descent/build/worker','--output',target]);assert not target.exists();faults.append('coherent_partition_rebinding')
 result=dict(status='PASS',faults=faults,sources={name:sha(HERE/name)for name in('audit.cpp','build.py','replay_partition.py','verify.py','faults.py')},native_build_sha256=sha(native.with_suffix('.build.json')),positive_control_sha256=sha(original_audits/'ancestry.json'))
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
