"""Look for verified 30-input witnesses among the unresolved ten-dimensional alternating forms."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import struct
import subprocess
import time

from check_arrays import HERE,LAYOUT,header,sha

D2=HERE.parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    p.add_argument('--sample',type=int,required=True);p.add_argument('--neutral-steps',type=int,default=0)
    p.add_argument('--workers',type=int,default=2);p.add_argument('--seed',type=int,default=1172)
    p.add_argument('--bounds',type=Path,default=D2/'results/alternating10-input-bounds')
    p.add_argument('--source',type=Path,default=HERE/'source')
    p.add_argument('--batch',type=int,default=512)
    p.add_argument('--salt',type=int,required=True)
    p.add_argument('--excursions',action='store_true',help='Allow verified intermediate supports of weight 34')
    a=p.parse_args();assert __debug__ and a.sample>0 and a.workers>0 and a.neutral_steps>=0 and a.batch>0
    a.output.mkdir(exist_ok=False,parents=True);bounds=a.bounds
    doc=json.loads((bounds/'bounds.json').read_bytes())
    assert doc['status']=='PASS' and doc['complete_catalog_invariant_replayed']
    lows=bounds/'lower-bounds-u8.bin';highs=bounds/'upper-bounds-u8.bin'
    assert doc['files'][lows.name]==sha(lows) and doc['files'][highs.name]==sha(highs)
    population=[i for i,(x,y) in enumerate(zip(lows.read_bytes(),highs.read_bytes(),strict=True)) if (x,y)==(30,32)]
    assert len(population)==doc['remaining_classes']
    indices=sorted(random.Random(a.seed).sample(population,a.sample)) if a.sample<len(population) else population
    paths=[a.source/(k+'.npy') for k in ('forms','corrections_rm6')]
    offs=[header(f,LAYOUT[f.stem]) for f in paths]
    meta=json.loads((a.source.parent/'source.json').read_bytes())
    for f in paths:assert sha(f)==meta['files'][f.name]['sha256']
    exe=a.output/'find-neighbour'
    source=HERE/('affine_excursions.cpp' if a.excursions else 'flat_nonbacktracking.cpp')
    subprocess.run(['c++','-std=c++20','-O3',str(source),'-o',str(exe)],check=True)
    if a.excursions:
        check=subprocess.check_output([str(exe),'--control'],text=True).splitlines()
        assert check==['5 62','6 2604']
    tasks=[]
    with paths[0].open('rb') as f0,paths[1].open('rb') as f1:
        for start in range(0,len(indices),a.batch):
            work=a.output/f'batch-{start:07}'
            with work.with_suffix('.bin').open('wb') as dst:
                for i in indices[start:start+a.batch]:
                    f0.seek(offs[0]+16*i);f1.seek(offs[1]+112*i)
                    dst.write(struct.pack('<Q',i)+f0.read(16)+f1.read(112))
            tasks.append(work)
    def run(work):
        dest=work.with_suffix('.txt')
        subprocess.run([str(exe),str(work.with_suffix('.bin')),str(dest),str(a.neutral_steps),str(a.salt)],check=True)
        return dest
    t=time.monotonic()
    dest=a.output/'hits.txt';resolved=0
    with ThreadPoolExecutor(max_workers=a.workers) as pool, dest.open('wb') as combined:
        for part in pool.map(run,tasks):
            with part.open('rb') as source_file:
                for line in source_file:
                    combined.write(line);resolved+=1
    doc=dict(sample=len(indices),resolved=resolved,neutral_steps=a.neutral_steps,seed=a.seed,salt=a.salt,
             workers=a.workers,batch=a.batch,seconds=time.monotonic()-t,source_sha256=sha(source),driver_sha256=sha(Path(__file__)),
             compiler_sha256=sha(exe),hits_sha256=sha(dest),bounds_sha256=sha(bounds/'bounds.json'))
    if a.excursions:
        doc.update(search_mode='affine-excursion',maximum_intermediate_weight=34,flat_control=check)
    (a.output/'search.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(doc,flush=True)


if __name__=='__main__':main()
