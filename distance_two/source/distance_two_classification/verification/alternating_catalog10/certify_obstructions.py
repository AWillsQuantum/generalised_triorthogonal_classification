"""Prove exact length 32 by explicitly embedding the certified hard nine-dimensional output."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import argparse
import json
import struct
import subprocess

from check_arrays import HERE,LAYOUT,file_row,header,sha
from extension_action import D2,apply,read,rref
from extension_classes import restrict


def words(physical):
    result=0;pos=0
    for i,x in enumerate(physical):
        result|=(x.bit_count()%2)<<pos;pos+=1
        for j in range(i):
            result|=((x&physical[j]).bit_count()%2)<<pos;pos+=1
        for j,k in combinations(range(i),2):
            result|=((x&physical[j]&physical[k]).bit_count()%2)<<pos;pos+=1
    return [(result>>(64*k))&((1<<64)-1) for k in range((pos+63)//64)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent',type=Path);p.add_argument('classes',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();assert __debug__ and not args.output.exists()
    desc=read(args.parent/'bounds.json')
    for f,h in desc['files'].items():assert sha(args.parent/f)==h
    cert=read(args.classes/'certificate.json')
    assert cert['status']=='PASS' and cert['hyperplane_minimum']==32 and cert['hyperplane_catalog_entry']==53
    dataset=args.classes/'classes.json';assert sha(dataset)==cert['witnesses_sha256']
    records=read(dataset)
    old=read(D2/'verification/alternating_catalog9/form53-lower-bound.json')
    worker=D2/'verification/intrinsic_normalization/normalize'
    assert old['coset_weight_lower_bound']==32 and old['worker_sha256']==sha(worker)
    reference=read(D2/'results/alternating-nine-global-pareto.json')
    assert reference['evidence']['verification/alternating_catalog9/form53-lower-bound.json']==sha(D2/'verification/alternating_catalog9/form53-lower-bound.json')
    nine,=[v for v in reference['protocols'] if v['catalog_entry']==53]
    assert words([apply(nine['logical_rows'],b) for b in old['protocol_to_common_basis']])==old['common_words']
    assert nine['n']==32 and nine['output_id']==old['output_id']
    forms=HERE/'source/forms.npy';hashes=HERE/'source/hashes.npy'
    meta=read(HERE/'source.json');assert all(sha(f)==meta['files'][f.name]['sha256'] for f in (forms,hashes))
    formoffset=header(forms,LAYOUT['forms']);hashoffset=header(hashes,LAYOUT['hashes'])
    low=bytearray((args.parent/'lower-bounds-u8.bin').read_bytes());hi=(args.parent/'upper-bounds-u8.bin').read_bytes()
    payload=[];previous=set()
    for rec in records:
        i=rec['catalog_index'];rows=rec['physical_logical_rows'];h=rec['restriction_normal']
        assert i not in previous and (low[i],hi[i])==(30,32) and len(rows)==10;previous.add(i)
        assert all(0<v<1<<32 for v in rows) and len(rref([*rows,2**32-1]))==11
        assert len({sum(((v>>s)&1)<<j for j,v in enumerate(rows)) for s in range(32)})==32
        assert all((x&y).bit_count()%2==0 for x in rows for y in rows)
        coeff=sum(((rows[i]&rows[j]&rows[k]).bit_count()%2)<<bit for bit,(i,j,k) in enumerate(combinations(range(10),3)))
        assert coeff==file_row(forms,formoffset,16,i) and rec['catalog_hash']==file_row(hashes,hashoffset,8,i)
        payload.append(' '.join(map(str,[9,*words(restrict(rows,h))])))
    reply=subprocess.check_output([str(worker)],input='\n'.join(payload)+'\n',text=True,timeout=1200)
    witnesses=[]
    for rec,line in zip(records,reply.splitlines(),strict=True):
        normal=rec['restriction_normal'];norm=json.loads(line)
        assert norm['bounded'] and norm['words']==old['common_words'] and len(rref(norm['basis']))==9
        generators=restrict([1<<j for j in range(10)],normal)
        embedding=[apply(generators,b) for b in norm['basis']]
        assert len(rref(embedding))==9 and all((v&normal).bit_count()%2==0 for v in embedding)
        physical=rec['physical_logical_rows']
        assert words([apply(physical,b) for b in embedding])==old['common_words']
        i=rec['catalog_index'];low[i]=32
        witnesses.append(dict(catalog_index=i,catalog_hash=rec['catalog_hash'],physical_rows=physical,
                              common_nine_basis_in_ten_rows=embedding))
    out=args.output;out.mkdir();(out/'lower-bounds-u8.bin').write_bytes(low)
    for name in desc['files']:
        if name!='lower-bounds-u8.bin':(out/name).hardlink_to(args.parent/name)
    proof_file=args.classes/'explicit-embeddings.json'
    proof=dict(status='PASS',classes=len(witnesses),embedding_target_words=old['common_words'],witnesses=witnesses,
               hard_restriction_certificate_sha256=sha(D2/'verification/alternating_catalog9/form53-lower-bound.json'),
               nine_global_certificate_sha256=sha(D2/'results/alternating-nine-global-pareto.json'),
               marked_extension_certificate_sha256=sha(args.classes/'certificate.json'),
               embedding_solver_sha256=sha(worker),source_sha256=sha(Path(__file__)))
    proof_bytes=(json.dumps(proof,separators=(',',':'))+'\n').encode()
    if proof_file.exists():assert proof_file.read_bytes()==proof_bytes
    else:proof_file.write_bytes(proof_bytes)
    exact=Counter(x for x,y in zip(low,hi,strict=True) if x and x==y)
    remaining=sum(x!=y for x,y in zip(low,hi,strict=True))
    assert len(witnesses)==desc['remaining_classes']-remaining and sum(exact.values())+remaining==desc['number_of_intrinsic10_outputs']
    new=dict(desc,files={p.name:sha(p) for p in out.iterdir()},exact_minima=sum(exact.values()),exact_input_counts=exact,
             remaining_classes=remaining,parent_bounds_sha256=sha(args.parent/'bounds.json'),new_exact32_classes=len(witnesses),
             new_exact30_classes=0,restriction_lower_bound_proof=str(proof_file.resolve().relative_to(D2)),
             restriction_lower_bound_proof_sha256=sha(proof_file),refinement_source_sha256=sha(Path(__file__)))
    (out/'bounds.json').write_text(json.dumps(new,indent=2)+'\n')
    print(len(witnesses),sum(exact.values()),remaining,flush=True)


if __name__=='__main__':main()
