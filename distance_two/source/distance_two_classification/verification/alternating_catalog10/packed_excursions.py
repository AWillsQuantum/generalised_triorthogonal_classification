"""Run a finite, content-addressed sample with a separate 30-point witness for every improvement."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,required=True)
    args=parser.parse_args(); assert __debug__ and args.workers>0
    root=args.package;out=args.output
    meta=json.loads((root/'manifest.json').read_bytes())
    for file,digest in meta['files'].items():assert sha(root/file)==digest
    if hasattr(os,'sched_getaffinity'):
        assert len(os.sched_getaffinity(0))>=args.workers
    out.mkdir(exist_ok=True,parents=True)
    exe=out/'search'
    compiler='/opt/cray/pe/gcc-native/14/bin/g++' if Path('/opt/cray/pe/gcc-native/14/bin/g++').exists() else 'c++'
    subprocess.run([compiler,'-std=c++20','-O3','-static-libstdc++','-static-libgcc',str(root/'affine_excursions.cpp'),'-o',str(exe)],check=True)
    assert subprocess.check_output([str(exe),'--control'],text=True).splitlines()==['5 62','6 2604']
    def one(name):
        dest=out/(Path(name).stem+'.txt')
        if not dest.exists():
            tmp=dest.with_suffix('.writing')
            subprocess.run([str(exe),str(root/name),str(tmp),str(meta['steps']),str(meta['salt']),'--supports'],check=True)
            tmp.replace(dest)
        return dest
    start=time.monotonic();seen=set();hashes={}
    with ThreadPoolExecutor(max_workers=args.workers) as pool,(out/'hits.txt').open('wb') as merged:
        for part in pool.map(one,meta['batches']):
            hashes[part.name]=sha(part)
            for line in part.open('rb'):
                idx,*points=map(int,line.split())
                assert idx not in seen and len(set(points))==len(points)==30
                seen.add(idx);merged.write(line)
    report=dict(status='PASS',sample=meta['sample'],resolved=len(seen),bounds_sha256=meta['bounds_sha256'],
                catalog_basis=True,hits_sha256=sha(out/'hits.txt'),parts=hashes,
                manifest_sha256=sha(root/'manifest.json'),native_sha256=sha(exe),
                workers=args.workers,compiler=subprocess.check_output([compiler,'--version'],text=True).splitlines()[0],
                elapsed=time.monotonic()-start)
    (out/'search.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    print(report['sample'],report['resolved'],report['elapsed'],flush=True)


if __name__=='__main__':main()
