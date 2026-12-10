"""Pin complete shortened rank7/8 parents and emit bounded padded length34 files."""
import argparse,hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--chunk',type=int,default=512);a=p.parse_args();assert __debug__ and 1<=a.chunk<=1024 and not a.output.exists();a.output.mkdir(parents=True)
 audit=D/'analysis/check-domain-n33-audit.json';bound=json.loads(audit.read_bytes());assert bound['passed']and bound['length']==33;parts=[];parents={}
 for r in(8,9):
  relative=f'rank-{r:02d}/parents.txt';source=D/'results/engaging/check-domain-n33'/relative;assert sha(source)==bound['receipt_sha256_inventory'][relative];lines=source.read_bytes().splitlines(keepends=True);header=lines.pop(0).decode().split();assert header[:5]==['D2CHECK1','33','8','1',str(r-1)]and int(header[5])==len(lines)
  assert all(len(line.split())==r-1 and all(0<int(v)<1<<33 for v in line.split())for line in lines);parents[str(r)]=dict(records=len(lines),source_sha256=sha(source),source=relative)
  for first in range(0,len(lines),a.chunk):
   block=lines[first:first+a.chunk];body=b''.join(block);padded=f'D2CHECK1 34 8 1 {r-1} {len(block)}\n'.encode()+body;name=f'r{r}-{first:09d}-{len(block):04d}.txt';(a.output/name).write_bytes(padded);parts.append(dict(id=len(parts),r=r,first=first,count=len(block),file=name,body_sha256=hashlib.sha256(body).hexdigest(),sha256=hashlib.sha256(padded).hexdigest()))
 manifest=dict(schema='d2-shortened-check-input-v1',n=34,ranks=[8,9],complete_parent_domain=True,previous_audit_sha256=sha(audit),parent_sources=parents,parts=parts,chunk=a.chunk,source_sha256=sha(pathlib.Path(__file__).resolve()),native_worker_sha256=sha(H/'check-domain-step'),native_build_sha256=sha(H/'check-domain-step.build.json'),native_source_hashes=bound['source_hashes'])
 assert manifest['native_worker_sha256']==bound['native_sha256']and manifest['native_build_sha256']==bound['build_receipt_sha256']
 (a.output/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n');print(json.dumps(dict(parts=len(parts),parent_sources=parents,manifest_sha256=sha(a.output/'manifest.json'))))
if __name__=='__main__':main()
