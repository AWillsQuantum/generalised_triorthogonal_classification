"""Tighten exact minima using explicit matrices, verified independently of how they were found."""
import argparse
from array import array
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from check_arrays import HERE, LAYOUT, header, sha
from refine_flats import rank

D2=HERE.parents[1]


def read(path):return json.loads(path.read_bytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--packed',type=Path,action='append',default=[])
    parser.add_argument('--physical',type=Path,action='append',default=[])
    args=parser.parse_args();assert __debug__ and sys.byteorder=='little' and not args.output.exists()
    descriptor=read(args.parent/'bounds.json')
    assert descriptor['status']=='PASS' and descriptor['complete_catalog_invariant_replayed']
    for n,h in descriptor['files'].items():assert sha(args.parent/n)==h
    low=(args.parent/'lower-bounds-u8.bin').read_bytes();high=bytearray((args.parent/'upper-bounds-u8.bin').read_bytes())
    old={int(i):v for i,v in read(args.parent/'shorter-supports.json').items()}
    source=read(HERE/'source.json');paths=[HERE/'source'/(n+'.npy') for n in ('forms','hashes')]
    for p in paths:assert sha(p)==source['files'][p.name]['sha256']
    formdata=paths[0].read_bytes();offset=header(paths[0],LAYOUT['forms'])
    hw=array('Q')
    with paths[1].open('rb') as f:
        f.seek(header(paths[1],LAYOUT['hashes']));hw.fromfile(f,len(low));assert not f.read(1)
    worker=D2/'results/alternating10-physical28/hash-physical'
    assert sha(worker)==descriptor['evidence'][str(worker.relative_to(D2))]
    triples=list(combinations(range(10),3))
    best={};sources={};checked=Counter()
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        packed=Path(tmp)/'rows.bin';values=Path(tmp)/'hashes.bin';physical_ids=[]
        with packed.open('wb') as raw:
            for in_catalog_basis,directory in [(True,p) for p in args.packed]+[(False,p) for p in args.physical]:
                run=read(directory/'search.json');hits=directory/'hits.txt'
                assert run['status']=='PASS' and sha(hits)==run['hits_sha256']
                starts=None
                if in_catalog_basis:
                    stage=D2/'staging'/directory.name
                    assert sha(stage/'manifest.json')==run['manifest_sha256'] and run['catalog_basis']
                    meta=read(stage/'manifest.json');starts=set()
                    for name in meta['batches']:
                        f=stage/name;assert sha(f)==meta['files'][name]
                        contents=f.read_bytes(); assert len(contents)%136==0
                        for pos in range(0,len(contents),136):
                            i=struct.unpack_from('<Q',contents,pos)[0];assert i not in starts
                            assert contents[pos+8:pos+24]==formdata[offset+16*i:offset+16*(i+1)]
                            starts.add(i)
                    assert len(starts)==run['sample']
                seen=set()
                for line in hits.open():
                    i,*items=map(int,line.split())
                    assert 0<=i<len(low) and low[i]==30 and high[i] in (30,32) and i not in seen
                    if starts is not None:assert i in starts
                    seen.add(i)
                    if in_catalog_basis:
                        support=items
                        assert len(support)==30 and support==sorted(set(support)) and all(0<=x<1024 for x in support)
                        rows=[sum(((x>>k)&1)<<j for j,x in enumerate(support)) for k in range(10)]
                    else:
                        key,*rows=items;assert key==hw[i] and len(rows)==10 and all(0<v<1<<30 for v in rows)
                        support=sorted(sum(((v>>j)&1)<<k for k,v in enumerate(rows)) for j in range(30))
                        assert len(set(support))==30
                    assert rank([*rows,(1<<30)-1])==11 and all((x&y).bit_count()%2==0 for x in rows for y in rows)
                    if in_catalog_basis:
                        word=sum(((rows[a]&rows[b]&rows[c]).bit_count()%2)<<j for j,(a,b,c) in enumerate(triples))
                        assert word==int.from_bytes(formdata[offset+16*i:offset+16*(i+1)],'little')
                    else:
                        # An independently compiled native invariant links this randomly based physical tensor to its catalog orbit.
                        raw.write(struct.pack('<10I',*rows));physical_ids.append(i)
                    if high[i]!=low[i] and (i not in best or support<best[i]):best[i]=support
                assert len(seen)==run['resolved']
                sources[str(directory.resolve().relative_to(D2))]=dict(report_sha256=sha(directory/'search.json'),hits_sha256=sha(hits))
                checked['direct_moments' if in_catalog_basis else 'invariant']+=len(seen)
        if physical_ids:
            subprocess.run([str(worker),str(packed),str(values),'0',str(len(physical_ids))],check=True)
            verified=array('Q');verified.frombytes(values.read_bytes())
            assert all(hw[i]==k for i,k in zip(physical_ids,verified,strict=True))
    assert best and not best.keys()&old.keys()
    for i in best:high[i]=30
    out=args.output;out.mkdir()
    for name in ('lower-bounds-u8.bin','earlier-ids.json','length28-representatives.json'):
        (out/name).hardlink_to(args.parent/name)
    (out/'upper-bounds-u8.bin').write_bytes(high)
    supports=out/'shorter-supports.json';supports.write_text(json.dumps(old|best,sort_keys=True,separators=(',',':'))+'\n')
    exact=Counter(x for x,y in zip(low,high,strict=True) if x==y and x)
    rem=sum(x!=y for x,y in zip(low,high,strict=True))
    assert len(best)+rem==descriptor['remaining_classes'] and sum(exact.values())+rem==descriptor['number_of_intrinsic10_outputs']
    result=dict(descriptor,files={p.name:sha(p) for p in out.iterdir()},exact_minima=sum(exact.values()),exact_input_counts=exact,
                remaining_classes=rem,new_exact30_classes=len(best),new_exact32_classes=0,positive_supports_sha256=sha(supports),parent_bounds_sha256=sha(args.parent/'bounds.json'),
                searches=sources,independent_positive_checks=checked,refinement_source_sha256=sha(Path(__file__)))
    (out/'bounds.json').write_text(json.dumps(result,indent=2)+'\n')
    print(len(best),sum(exact.values()),rem,flush=True)


if __name__=='__main__':main()
