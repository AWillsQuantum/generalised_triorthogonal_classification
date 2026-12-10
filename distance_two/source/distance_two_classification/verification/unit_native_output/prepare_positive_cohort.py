"""Reconstruct selected positive witnesses; deliberately no ancestry claim."""
import hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 parts=D/'data/restriction30-pm62920946-parts';canonical=D/'data/unit30-q11-compact-pm62920946';partition=json.loads((parts/'partition.json').read_bytes());audit=json.loads((parts/'independent-partition.json').read_bytes());manifest=json.loads((canonical/'manifest.json').read_bytes())
 assert audit['status']=='PASS'and audit['partition_sha256']==sha(parts/'partition.json')and manifest['unique']==partition['parents_in_parts']==audit['covered']==23391008
 assert not manifest['complete_projective_unit_sector']and manifest['union_sha256']==sha(canonical/'union.bin')
 dest=D/'data/unit30-q11-positive-cohort';dest.mkdir(exist_ok=False);target=dest/'q11-logical-u32be.bin';count=0;logical=hashlib.sha256();part_pins=[]
 with target.open('xb')as out,(canonical/'union.bin').open('rb')as raw:
  for entry in partition['parts']:
   source=parts/entry['name'];assert entry['excluded']==0 and entry['first_raw']==count and entry['end_raw']==count+entry['parents']and sha(source)==entry['physical_sha256'];number=0
   with source.open('rb')as f:
    while body:=f.read(44*65536):
     assert len(body)%44==0;size=len(body)//44;block=raw.read(72*size);assert len(block)==72*size
     assert all(block[offset:offset+4]==(30+256+65536*11).to_bytes(4,'big')for offset in range(0,len(block),72))
     assert body==b''.join(block[offset+12:offset+56]for offset in range(0,len(block),72));out.write(body);logical.update(body);number+=size
   assert number==entry['parents'];count+=number;part_pins.append(dict(file=entry['name'],sha256=entry['physical_sha256'],records=number))
  assert not raw.read(1)
 assert count==23391008 and target.stat().st_size==44*count
 proof=dict(schema='d2-projective-canonical-pilot-v1',n=30,k=11,records=count,complete_projective_unit_sector=False,files={target.name:logical.hexdigest()},canonical_union_sha256=manifest['union_sha256'],canonical_manifest_sha256=sha(canonical/'manifest.json'),partition_sha256=sha(parts/'partition.json'),partition_audit_sha256=sha(parts/'independent-partition.json'),ordered_logical_bytes_independently_compared=True,source_sha256=sha(pathlib.Path(__file__).resolve()),parts=part_pins,scope='Selected positive-witness cohort only. Every ordered44-byte logical record matches the pinned canonical union. Full source ancestry/completeness is not claimed; the normalizer independently validates all physical rows and tensor bases before accepting each interval. A later ancestry certificate can admit the same exact bytes without rewriting normalization receipts.')
 (dest/'positive.proof.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(dict(records=count,logical_sha256=logical.hexdigest(),proof_sha256=sha(dest/'positive.proof.json'))))
if __name__=='__main__':main()
