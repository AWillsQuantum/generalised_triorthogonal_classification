"""Normalize a pinned list of intrinsic tensor keys; keep an explicit basis for every match."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('native',type=Path);p.add_argument('--workers',type=int,required=True);a=p.parse_args()
    assert __debug__ and a.workers>0
    meta=json.loads(a.input.with_name('keys.json').read_bytes());assert meta['keys_sha256']==sha(a.input)
    build=a.native.with_suffix('.build.json');b=json.loads(build.read_bytes());assert b['binary_sha256']==sha(a.native)==meta['binary_sha256']
    assert sha(build)==meta['build_sha256'] and b['inputs']['source_sha256']==meta['normalizer_source_sha256']
    keys=gzip.decompress(a.input.read_bytes()).decode().splitlines();assert len(keys)==len(set(keys))==meta['keys']
    a.output.mkdir(parents=True,exist_ok=True);t=time.monotonic()
    def block(start):
        ks=keys[start:start+128];path=a.output/f'block-{start:08}.jsonl.gz'
        if path.exists():
            data=gzip.decompress(path.read_bytes()).splitlines();assert [json.loads(s)[0] for s in data]==ks
            return sha(path)
        orders=[]
        for tag in ks:
            q,v=tag.split('_');orders.append(' '.join([q,*[str(int(v[i:i+16],16)) for i in range(0,len(v),16)]]))
        proc=subprocess.run([str(a.native)],input='\n'.join(orders)+'\n',text=True,capture_output=True,check=True,timeout=600)
        out=[]
        for tag,line in zip(ks,proc.stdout.splitlines(),strict=True):
            v=json.loads(line);assert v['q']==int(tag.split('_')[0]) and bool(v['bounded'])==(v['words'] is not None if 'words' in v else False)
            if v['bounded']:
                assert len(v['basis'])==v['q']
            out.append(json.dumps([tag,v],separators=(',',':')))
        tmp=path.with_suffix('.tmp');tmp.write_bytes(gzip.compress(('\n'.join(out)+'\n').encode(),mtime=0,compresslevel=3));tmp.replace(path)
        return sha(path)
    starts=list(range(0,len(keys),128))
    with ThreadPoolExecutor(max_workers=a.workers) as pool:hashes=list(pool.map(block,starts))
    result=dict(status='PASS',input_sha256=sha(a.input),input_description_sha256=sha(a.input.with_name('keys.json')),keys=len(keys),
                native_sha256=sha(a.native),build_sha256=sha(build),source_sha256=sha(Path(__file__)),blocks=dict(zip(starts,hashes)),seconds=time.monotonic()-t)
    (a.output/'normalization.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(keys),len(starts),result['seconds'],flush=True)


if __name__=='__main__':main()
