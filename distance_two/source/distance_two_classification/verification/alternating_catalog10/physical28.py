"""Assign all length-28 ten-logical-row physical outputs the external catalog invariant."""
import argparse
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
import sys
from check_arrays import HERE, LAYOUT, header, sha

D2=HERE.parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,required=True)
    args=parser.parse_args();assert __debug__ and args.workers>0 and sys.byteorder=='little'
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    proof=D2/'verification/projective_stream/n28-q10-audit.json'
    ancestry=json.loads(proof.read_bytes())
    assert ancestry['status']=='PASS'
    audit=next(r for r in ancestry['levels'] if (r['k'],r['n'])==(10,28))
    corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283/manifest.json'
    level=json.loads(corpus.read_bytes())['levels']['10']
    raw=D2/level['raw_path']
    assert sha(raw)==audit['raw_sha256']==level['raw_sha256']
    packed=out/'rows-u32le.bin';dims=bytearray()
    with packed.open('wb') as f, raw.open() as r:
        for line in r:
            obj=json.loads(line)
            if obj['kind']=='projective_census':
                assert obj==level['census'] and not r.readline()
                break
            assert obj['check_rows']==[(1<<28)-1] and obj['k']==10 and obj['n']==28
            f.write(struct.pack('<10I',*obj['logical_rows']));dims.append(obj['intrinsic_k'])
    n=len(dims);assert n==audit['nonzero_orbits']==audit['projective_orbits']==level['census']['nonzero_representatives']
    exe=out/'hash-physical'
    subprocess.run(['c++','-O3','-std=c++20','-I'+str(HERE/'source'),str(HERE/'hash_rows.cpp'),'-o',str(exe)],check=True)
    def one(start):
        size=min(8192,n-start);p=out/f'part-{start:08}.bin'
        subprocess.run([str(exe),str(packed),str(p),str(start),str(size)],check=True,timeout=900)
        assert p.stat().st_size==size*8
        return p.read_bytes()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        blob=b''.join(pool.map(one,range(0,n,8192)))
    values=array('Q');values.frombytes(blob)
    hash_file=out/'physical-hashes-u64le.bin';hash_file.write_bytes(blob)
    path=HERE/'source/hashes.npy';offset=header(path,LAYOUT['hashes']);all_hash=array('Q')
    with path.open('rb') as f:f.seek(offset);all_hash.fromfile(f,LAYOUT['hashes'][1][0])
    dim_path=HERE/'source/dims.npy';off=header(dim_path,LAYOUT['dims'])
    with dim_path.open('rb') as f:f.seek(off);all_dims=f.read()
    used=set(values)
    relevant={x:(i,all_dims[i]) for i,x in enumerate(all_hash) if x in used}
    assert len(relevant)==len(used) and all(relevant[x][1]==d for x,d in zip(values,dims,strict=True))
    ids=sorted({relevant[x][0] for x in used if relevant[x][1]==10})
    indices=out/'observed-dimension10-catalog-indices-u32le.bin'
    with indices.open('wb') as f:array('I',ids).tofile(f)
    doc=dict(status='PASS',physical_candidates=n,physical_by_intrinsic=Counter(dims),
             distinct_invariants_by_intrinsic=Counter(d for i,d in relevant.values()),
             intrinsic10_catalog_indices_sha256=sha(indices),raw_sha256=sha(raw),ancestry_sha256=sha(proof),
             original_hashes_sha256=sha(path),original_dims_sha256=sha(dim_path),external_invariant_sha256=sha(HERE/'source/invariant.h'),
             physical_hashes_sha256=sha(hash_file),packed_input_sha256=sha(packed),source_sha256=sha(HERE/'hash_rows.cpp'),
             header_sha256=sha(HERE/'cubic.hpp'),driver_sha256=sha(Path(__file__)),binary_sha256=sha(exe))
    (out/'audit.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(n,doc['distinct_invariants_by_intrinsic'],flush=True)


if __name__=='__main__':main()
