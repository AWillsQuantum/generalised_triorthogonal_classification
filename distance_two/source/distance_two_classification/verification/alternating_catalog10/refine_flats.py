"""Independently replay every reported affine-flat move and tighten only witnessed costs."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import struct

from check_arrays import HERE,LAYOUT,header,sha

D2=HERE.parents[1]


def read(p):return json.loads(p.read_bytes())


def rank(rows):
    pivots={}
    for r in rows:
        while r:
            bit=r.bit_length()
            if bit in pivots:r^=pivots[bit]
            else:pivots[bit]=r;break
    return len(pivots)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent',type=Path);p.add_argument('output',type=Path)
    p.add_argument('runs',type=Path,nargs='+');a=p.parse_args()
    assert __debug__ and not a.output.exists()
    source=read(a.parent/'bounds.json')
    assert source['status']=='PASS' and source['complete_catalog_invariant_replayed']
    for name,digest in source['files'].items():assert sha(a.parent/name)==digest
    metadata=read(HERE/'source.json');paths=[HERE/'source'/(name+'.npy') for name in ('forms','corrections_rm6')]
    offsets=[header(path,LAYOUT[path.stem]) for path in paths]
    for path in paths:assert sha(path)==metadata['files'][path.name]['sha256']
    evals=[sum(1<<x for x in range(1024) if x&m==m) for m in range(1024)]
    triples=list(combinations(range(10),3))
    cube=[evals[1023^sum(1<<i for i in t)] for t in triples]
    correction=[evals[sum(1<<i for i in t)] for d in range(7) for t in combinations(range(10),d)]
    def evaluate(bits,table):
        out=0
        while bits:
            b=bits&-bits;out^=table[b.bit_length()-1];bits^=b
        return out
    lower=(a.parent/'lower-bounds-u8.bin').read_bytes();upper=bytearray((a.parent/'upper-bounds-u8.bin').read_bytes())
    old={int(k):v for k,v in read(a.parent/'shorter-supports.json').items()} if 'shorter-supports.json' in source['files'] else {}
    best={};splits=Counter();sources={}
    with paths[0].open('rb') as forms,paths[1].open('rb') as corr:
        for run in a.runs:
            search=read(run/'search.json');file=run/'hits.txt';assert search['hits_sha256']==sha(file)
            assert search['bounds_sha256']==sha(a.parent/'bounds.json')
            sources[str(run.resolve().relative_to(D2))]=dict(search_file_sha256=sha(run/'search.json'),hits_sha256=sha(file))
            visited=set()
            for line in file.open():
                i,steps,*points=map(int,line.split())
                assert i not in old and i not in visited and lower[i]==30 and (upper[i]==32 or i in best);visited.add(i)
                assert 1<=steps<=search['neutral_steps']+1 and len(points)==steps*16
                forms.seek(offsets[0]+16*i);formal=int.from_bytes(forms.read(16),'little')
                corr.seek(offsets[1]+112*i);bits=evaluate(formal,cube)^evaluate(int.from_bytes(corr.read(112),'little'),correction)
                assert bits.bit_count()==32
                for j in range(steps):
                    flat=points[j*16:j*16+16]
                    assert len(set(flat))==16 and all(0<=x<1024 for x in flat)
                    assert rank(x^flat[0] for x in flat)==4
                    flip=sum(1<<x for x in flat)
                    if search.get('search_mode')=='affine-excursion':
                        assert search['maximum_intermediate_weight']==34 and search['flat_control']==['5 62','6 2604']
                        assert (bits&flip).bit_count()>=7
                        bits^=flip
                        assert (bits.bit_count()==30 if j==steps-1 else bits.bit_count() in (32,34))
                    else:
                        assert (bits&flip).bit_count()==(9 if j==steps-1 else 8)
                        bits^=flip
                support=[x for x in range(1024) if bits>>x&1];assert len(support)==30
                logical=[sum(((v>>j)&1)<<k for k,v in enumerate(support)) for j in range(10)]
                assert rank([*logical,(1<<30)-1])==11 and all((v&w).bit_count()%2==0 for v in logical for w in logical)
                actual=sum(((logical[j]&logical[k]&logical[l]).bit_count()%2)<<t for t,(j,k,l) in enumerate(triples))
                assert actual==formal
                if i not in best or support<best[i]:best[i]=support
                splits[steps]+=1;upper[i]=30
            assert len(visited)==search['resolved']
    assert best and all(upper[i]==lower[i]==30 for i in best)
    a.output.mkdir(parents=True)
    for name in ('lower-bounds-u8.bin','earlier-ids.json','length28-representatives.json'):
        (a.output/name).hardlink_to(a.parent/name)
    (a.output/'upper-bounds-u8.bin').write_bytes(upper)
    supports=a.output/'shorter-supports.json';supports.write_text(json.dumps(old|best,sort_keys=True,separators=(',',':'))+'\n')
    files={f.name:sha(f) for f in a.output.iterdir()}
    counts=Counter(x for x,y in zip(lower,upper,strict=True) if x==y and x)
    uncertain=sum(x!=y for x,y in zip(lower,upper,strict=True))
    assert uncertain+len(best)==source['remaining_classes'] and counts[30]==int(source['exact_input_counts']['30'])+len(best)
    doc=dict(source,files=files,exact_minima=sum(counts.values()),exact_input_counts=counts,remaining_classes=uncertain,
             new_exact30_classes=len(best),positive_supports_sha256=sha(supports),move_counts=splits,searches=sources,
             parent_bounds_sha256=sha(a.parent/'bounds.json'),refinement_source_sha256=sha(Path(__file__)))
    (a.output/'bounds.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(len(best),counts[30],uncertain,flush=True)


if __name__=='__main__':main()
