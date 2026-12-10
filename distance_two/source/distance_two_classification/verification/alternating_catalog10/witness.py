"""Extract and verify one physical matrix and schedule from the intrinsic-ten bounds."""
import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from check_arrays import HERE,LAYOUT,direct_support,file_row,header,sha

D2=HERE.parents[1]
sys.path.insert(0,str(D2.parent/'research/verification'));from width import schedule


def read(path):return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bounds',type=Path);p.add_argument('index',type=int);p.add_argument('output',type=Path)
    a=p.parse_args();assert __debug__ and not a.output.exists()
    folder=a.bounds;doc=read(folder/'bounds.json')
    assert doc['status']=='PASS' and 0<=a.index<LAYOUT['dims'][1][0]
    for name,digest in doc['files'].items():assert sha(folder/name)==digest
    def entry(name):
        path=HERE/'source'/(name+'.npy')
        return file_row(path,header(path,LAYOUT[name]),int(LAYOUT[name][0][-1])*math.prod(LAYOUT[name][1][1:]),a.index)
    q=entry('dims');assert q==10
    lo=(folder/'lower-bounds-u8.bin').read_bytes()[a.index]
    hi=(folder/'upper-bounds-u8.bin').read_bytes()[a.index]
    i=str(a.index)
    label=None
    if hi<28:
        label=read(folder/'earlier-ids.json')[i]
        prior=D2/'results/frontier-through27.json'
        assert sha(prior)==doc['evidence'][str(prior.relative_to(D2))]
        old=next(r for r in read(prior)['protocols'] if r['output_id']==label and r['n']==hi)
        logical=[int(s[::-1],2) for s in old['generator_matrix_rows'][:10]]
    elif hi==28:
        pos=read(folder/'length28-representatives.json')[i]
        physical=D2/'results/alternating10-physical28'
        assert sha(physical/'rows-u32le.bin')==read(physical/'audit.json')['packed_input_sha256']
        with (physical/'rows-u32le.bin').open('rb') as f:
            f.seek(40*pos);logical=list(struct.unpack('<10I',f.read(40)))
    else:
        shorter=read(folder/'shorter-supports.json') if 'shorter-supports.json' in doc['files'] else {}
        points=shorter[i] if i in shorter else direct_support(entry('forms'),entry('corrections_rm6'))
        assert len(points)==hi
        logical=[sum(((v>>k)&1)<<j for j,v in enumerate(points)) for k in range(10)]
    assert len({sum(((v>>j)&1)<<k for k,v in enumerate(logical)) for j in range(hi)})==hi
    row_strings=[format(v,f'0{hi}b')[::-1] for v in [*logical,(1<<hi)-1]]
    timing=schedule(row_strings,10,list(range(1,hi+1)))
    assert timing['width']==11 and timing['live_rows'][-1]==11
    worker=D2/'results/alternating10-physical28/hash-physical'
    assert sha(worker)==doc['evidence'][str(worker.relative_to(D2))]
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        packed=Path(tmp)/'rows';result=Path(tmp)/'hash'
        packed.write_bytes(struct.pack('<10I',*logical))
        subprocess.run([str(worker),str(packed),str(result),'0','1'],check=True)
        output_hash=struct.unpack('<Q',result.read_bytes())[0]
        assert output_hash==entry('hashes')
    result=dict(catalog_doi='10.5281/zenodo.20773273',catalog_index=a.index,output_invariant_hex=f'{output_hash:016x}',
                verified_minimum_range=[lo,hi],n=hi,N=11,w=11,d_Z=2,intrinsic_k=10,k=10,r=1,
                generator_matrix_rows=row_strings,logical_rows=logical,check_rows=[(1<<hi)-1],schedule=timing,
                bounds_sha256=sha(folder/'bounds.json'),source_sha256=sha(Path(__file__)))
    if label:result['original_output_id']=label
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(a.index,lo,hi,output_hash,flush=True)


if __name__=='__main__':main()
