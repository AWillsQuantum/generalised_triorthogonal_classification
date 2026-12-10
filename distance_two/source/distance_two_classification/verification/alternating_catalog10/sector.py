"""Give exact unrestricted minima or a two-value bracket for intrinsic-ten alternating outputs."""
import argparse
from array import array
from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path
import struct
import subprocess
import sys

from check_arrays import HERE,LAYOUT,header,sha

D2=HERE.parents[1]


def read(path):
    return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--full-catalog-audit',type=Path)
    args=p.parse_args();assert __debug__ and sys.byteorder=='little'
    out=args.output;out.mkdir(exist_ok=False,parents=True)
    evidence={}
    def bind(path):
        evidence[str(path.resolve().relative_to(D2))]=sha(path)
        return evidence[str(path.resolve().relative_to(D2))]
    priorfile=D2/'results/frontier-through27.json'
    cert=D2/'results/through27-certification.json';bind(cert)
    assert read(cert)['complete_within_scope'] and read(cert)['evidence']['results/frontier-through27.json']==bind(priorfile)
    prior={}
    for r in read(priorfile)['protocols']:
        if r['intrinsic_k']!=10:continue
        rows=[int(s[::-1],2) for s in r['generator_matrix_rows']][:r['k']]
        if any((a&b).bit_count()%2 for a,b in combinations_with_replacement(rows,2)):continue
        assert (r['k'],r['r'],r['w'],r['N'])==(10,1,11,11) and r['output_id'] not in prior
        prior[r['output_id']]=(rows,r['n'])
    earlier=out/'earlier-physical-u32le.bin'
    with earlier.open('wb') as f:
        for rows,n in prior.values():f.write(struct.pack('<10I',*rows))
    physical=D2/'results/alternating10-physical28'
    aud=physical/'audit.json';a=read(aud);bind(aud)
    assert a['status']=='PASS' and a['ancestry_sha256']==bind(D2/'verification/projective_stream/n28-q10-audit.json')
    assert a['source_sha256']==bind(HERE/'hash_rows.cpp') and a['header_sha256']==bind(HERE/'cubic.hpp')
    assert a['binary_sha256']==bind(physical/'hash-physical') and a['external_invariant_sha256']==bind(HERE/'source/invariant.h')
    active=physical/'physical-hashes-u64le.bin';assert bind(active)==a['physical_hashes_sha256']
    values=array('Q')
    with active.open('rb') as f:values.fromfile(f,a['physical_candidates']);assert not f.read(1)
    first={}
    for i,h in enumerate(values):first.setdefault(h,i)
    older=out/'earlier-hashes-u64le.bin'
    subprocess.run([str(physical/'hash-physical'),str(earlier),str(older),'0',str(len(prior))],check=True)
    prior_hash=array('Q')
    with older.open('rb') as f:prior_hash.fromfile(f,len(prior));assert not f.read(1)
    assert len(set(prior_hash))==len(prior)
    previous={h:(oid,n) for (oid,(rows,n)),h in zip(prior.items(),prior_hash,strict=True)}
    uf=D2/'results/alternating10-physical-all/verification.json';local=read(uf);bind(uf)
    assert local['status']=='PASS' and local['complete_catalog'] and local['physical_constraints_checked']
    weights_file=uf.with_name('support-weights.bin')
    assert local['weight_file_sha256']==bind(weights_file)
    weights=weights_file.read_bytes()
    source=HERE/'source.json';meta=read(source);assert bind(source)==local['source_manifest_sha256']
    arrays={}
    for name,code in [('dims','B'),('hashes','Q')]:
        path=HERE/'source'/(name+'.npy');assert bind(path)==meta['files'][path.name]['sha256']
        offset=header(path,LAYOUT[name]);arr=array(code)
        with path.open('rb') as f:f.seek(offset);arr.fromfile(f,len(weights));assert not f.read(1)
        arrays[name]=arr
    count=HERE/'burnside.json';assert bind(count)==local['burnside_sha256'] and read(count)['levels'][-1]['orbits']==len(weights)+1
    ex=HERE/'exceptional-points.json';e=read(ex);bind(ex)
    assert e['status']=='PASS' and e['all_points_agree'] and e['authors_source_sha256']==a['external_invariant_sha256']
    if args.full_catalog_audit:
        check=read(args.full_catalog_audit);bind(args.full_catalog_audit)
        assert check['status']=='PASS' and check['complete_catalog'] and check['hashes_recomputed']
        for key in ('checked','source_manifest_sha256','source_sha256','common_source_sha256','driver_sha256','weight_file_sha256','burnside_sha256','distinct_recorded_hashes','weights','by_intrinsic_dimension'):
            assert local[key]==check[key]
        assert check['checked']==check['distinct_recorded_hashes']==len(weights)
    for note in ['PROOF.md','STRICT_EVEN.md','forced-pair-controls.json']:
        bind(D2/'verification/alternating_reduction'/note)
    lower=bytearray(len(weights));upper=bytearray(len(weights))
    witness28={};old_witnesses={};hist=Counter();remaining=0
    for idx,(q,h,w) in enumerate(zip(arrays['dims'],arrays['hashes'],weights,strict=True)):
        if q!=10:continue
        if h in previous:
            oid,v=previous[h];lo=hi=v
            old_witnesses[idx]=oid
        elif h in first:
            lo=hi=28;witness28[idx]=first[h]
        else:
            assert w in (30,32)
            lo,hi=30,w
        assert hi<=w
        lower[idx]=lo;upper[idx]=hi
        if lo==hi:hist[lo]+=1
        else:remaining+=1
    assert len(previous)==len(old_witnesses) and sum(hist.values())+remaining==3691212
    files={'lower-bounds-u8.bin':lower,'upper-bounds-u8.bin':upper,'earlier-ids.json':json.dumps(old_witnesses,separators=(',',':')).encode(),
           'length28-representatives.json':json.dumps(witness28,separators=(',',':')).encode()}
    for name,body in files.items():(out/name).write_bytes(body)
    stats=dict(schema='d2-alternating-intrinsic10-minima-v1',status='PASS',complete_catalog_invariant_replayed=bool(args.full_catalog_audit),
               exact_distance=2,intrinsic_dimension=10,full_footprint=11,compressed_footprint=11,
               exact_input_counts=hist,exact_minima=sum(hist.values()),remaining_possibilities=[30,32],remaining_classes=remaining,
               marked_outputs=len(weights)-arrays['dims'].count(10),number_of_intrinsic10_outputs=arrays['dims'].count(10),
               cost_file_index='zero-based published catalog row; zero lower/upper marks lower intrinsic dimension',
               files={s:sha(out/s) for s in files},evidence=evidence,source_sha256=sha(Path(__file__)))
    (out/'bounds.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(dict(hist),remaining,flush=True)


if __name__=='__main__':main()
