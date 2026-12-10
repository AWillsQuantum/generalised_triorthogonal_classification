"""Recover the entire known n=26 intrinsic-ten sector from its eleven-row parents."""
import argparse
from array import array
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

from check_arrays import HERE, LAYOUT, header, sha

D2=HERE.parents[1]


def read(path):
    return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=3)
    a=p.parse_args()
    assert __debug__ and sys.byteorder=='little' and a.workers>0 and not a.output.exists()
    a.output.mkdir()
    raw=D2/'results/engaging/26-unit-fast-layers-3710647c1f344b6b/raw-cache/n26-r1-a34a05dec8adf00e'
    parents=a.output/'parents-u32be.bin'
    routes={10:a.output/'direct-child-rows.bin',11:parents}
    files={};counts={};allowed=0
    for k,path in routes.items():
        source=raw/f'q{k}.jsonl'
        ref=read(D2/f'verification/spanning_tensor/unit26-q{k}-explicit.json')
        assert ref['level_sha256']==sha(source) and ref['receipt_sha256']==sha(raw/f'q{k}.receipt.json')
        files[str(k)]=sha(source)
        with source.open() as stream,path.open('wb') as output:
            physical=[]
            for line in stream:
                r=json.loads(line)
                if r['kind']!='raw_candidate':
                    assert not stream.readline()
                    break
                assert len(r['logical_rows'])==k and r['check_rows']==[(1<<26)-1] and r['n']==26 and r['d_Z']==2
                if k==10 and r['intrinsic_k']!=10:continue
                physical.append(r['logical_rows'])
                output.write(struct.pack(('>' if k==11 else '<')+str(k)+'I',*r['logical_rows']))
        counts[k]=len(physical)
        if k==11:
            # Independent binary uses a separate row-rank and column-difference implementation.
            tool=D2/'verification/projective_stream/physical'
            reply=subprocess.check_output([str(tool),'26','11'],input=''.join(' '.join(map(str,v))+'\n' for v in physical),text=True)
            admissible=[int(line.split()[1]) for line in reply.splitlines()]
            assert len(admissible)==counts[11];allowed=sum(admissible)
    old=D2/'results/alternating10-physical28/hash-physical';hashfile=a.output/'direct-child-hashes.bin'
    subprocess.run([str(old),str(routes[10]),str(hashfile),'0',str(counts[10])],check=True)
    expected=set(struct.unpack('<'+str(counts[10])+'Q',hashfile.read_bytes()))
    catalog=HERE/'source/hashes.npy';offset=header(catalog,LAYOUT['hashes'])
    assert sha(catalog)==read(HERE/'source.json')['files']['hashes.npy']['sha256']
    all_keys=array('Q')
    with catalog.open('rb') as f:
        f.seek(offset);all_keys.fromfile(f,LAYOUT['hashes'][1][0])
    lookup={k:i for i,k in enumerate(all_keys) if k in expected};assert lookup.keys()==expected
    target=a.output/'targets.bin'
    target.write_bytes(b''.join(struct.pack('<QI',k,i) for k,i in sorted(lookup.items())))
    exe=HERE/'hyperplane-build/restrict-hyperplanes';size=8;began=time.monotonic()
    def run(start):
        count=min(size,counts[11]-start);seen=a.output/f'hashes-{start:04}.bin';wits=a.output/f'witnesses-{start:04}.txt'
        summary=list(map(int,subprocess.check_output([str(exe),'26',str(parents),str(start),str(count),str(target),str(wits),str(seen)],text=True).split()))
        assert summary[0:2]==[count,count*2047]
        keys=array('Q');keys.frombytes(seen.read_bytes())
        assert len(keys)==len(set(keys))==summary[4] and set(keys)<=expected
        witnesses={}
        for line in wits.read_text().splitlines():
            i,k,*rows=map(int,line.split());assert k==all_keys[i] and k not in witnesses and len(rows)==10
            witnesses[k]=rows
        assert witnesses.keys()==set(keys)
        return summary,witnesses
    found={};totals=[0]*5
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for numbers,w in pool.map(run,range(0,counts[11],size)):
            totals=[x+y for x,y in zip(totals,numbers,strict=True)];found.update(w)
    assert found.keys()==expected and totals[2]==allowed and totals[0]==counts[11]
    packed=a.output/'checked-class-rows.bin';test=a.output/'checked-class-hashes.bin'
    packed.write_bytes(b''.join(struct.pack('<10I',*found[k]) for k in sorted(found)))
    subprocess.run([str(old),str(packed),str(test),'0',str(len(found))],check=True)
    assert list(struct.unpack('<'+str(len(found))+'Q',test.read_bytes()))==sorted(found)
    report=dict(status='PASS',n=26,full_parent_count=counts[11],hyperplanes=totals[1],
                projective_hyperplanes=allowed,intrinsic10_projective_hyperplanes=totals[3],
                independent_direct_k10_flags=counts[10],exact_output_classes=len(found),
                direct_raw_sha256=files,checked_witness_file_sha256=sha(packed),
                native_sha256=sha(exe),native_source_sha256=sha(HERE/'restrict_hyperplanes.cpp'),
                original_hash_verifier_sha256=sha(old),independent_incidence_verifier_sha256=sha(tool),
                source_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-began)
    (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(totals,len(found),flush=True)


if __name__=='__main__':main()
