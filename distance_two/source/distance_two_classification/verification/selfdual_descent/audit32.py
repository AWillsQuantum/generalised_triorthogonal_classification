"""Independent full-word flag groups and complete mass for the n32 catalogue."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from math import factorial
from pathlib import Path
import time

from audit_actual import D2,HERE,full_keys,lines,physical,read,rref,sha
from audit import isotropic


def main():
    started=time.monotonic();directory=D2/'verification/selfdual-seeds/n32';source=directory/'input-codes.jsonl';inputs=lines(source)
    cache=directory/'independent-full-key-parts';cache.mkdir(exist_ok=True);chunk=64
    def run(start):
        batch=inputs[start:start+chunk]
        flags=[(32,row['check_rows'],row['logical_rows']) for row in batch]
        path=cache/f'{start:06}.json';keys=full_keys(flags,path)
        return start,keys,sha(path)
    allkeys=[];inventory=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for start,keys,digest in pool.map(run,range(0,len(inputs),chunk)):
            assert start==len(allkeys);allkeys.extend(keys);inventory.append(dict(start=start,count=len(keys),sha256=digest))
            print(json.dumps(dict(validated_flags=len(allkeys),total=len(inputs))),flush=True)
    assert len(allkeys)==len(inputs)==3295 and len({tuple(row['key_words']) for row in allkeys})==3295
    order=factorial(32);expected=isotropic(15,15);total=projective_mass=projective=0;by_physical={}
    for row,key in zip(inputs,allkeys,strict=True):
        aut=key['automorphism_group_order'];assert aut>0 and order%aut==0;weight=order//aut;total+=weight
        valid,intrinsic,coefficient=physical(32,row['check_rows'],row['logical_rows'])
        assert valid==row['projective'] and intrinsic==row['intrinsic_k']
        if valid:projective+=1;projective_mass+=weight;assert coefficient==496 and intrinsic>0
        space=rref(row['logical_rows']+row['check_rows']);assert space not in by_physical;by_physical[space]=(key,weight)
    assert total==expected and projective==2564
    ledger_path=directory/'q15-ledger.jsonl';proof_path=ledger_path.with_suffix('.proof.json');proof=read(proof_path);ledger=lines(ledger_path)
    assert proof['ledger_sha256']==sha(ledger_path) and proof['mass']==expected and proof['orbits']==3295
    assert len(ledger)==3295 and len({tuple(row['key']) for row in ledger})==3295
    raw=[]
    for row in ledger:
        full=row['logical_rows']+[(1<<32)-1];key,weight=by_physical[rref(full)]
        assert row['automorphism_order']==key['automorphism_group_order'] and row['orbit_size']==weight
        valid,intrinsic,coefficient=physical(32,[(1<<32)-1],row['logical_rows'])
        if valid:raw.append(dict(kind='raw_candidate',n=32,k=15,r=1,intrinsic_k=intrinsic,d_Z=2,error_coefficient=coefficient,
                              orbit_size=weight,logical_rows=row['logical_rows'],check_rows=[(1<<32)-1]))
    output=lines(directory/'q15-raw.jsonl');census=output.pop();assert output==raw and census==proof['census']
    assert census['weighted_subspaces']==expected and census['projective_representatives']==census['nonzero_representatives']==2564
    assert census['weighted_projective']==census['weighted_nonzero']==projective_mass
    assert proof['raw_sha256']==sha(directory/'q15-raw.jsonl')
    result=dict(status='PASS',source_sha256=sha(Path(__file__)),input_sha256=sha(source),
        n=32,k=15,full_orbits=3295,full_mass=total,projective_orbits=projective,projective_mass=projective_mass,
        all_3295_independent_full_word_graphs=True,native_ledger_sha256=sha(ledger_path),native_proof_sha256=sha(proof_path),
        key_parts=inventory,elapsed_seconds=time.monotonic()-started,
        scope='Complete maximal unit-check isotropic/projective enumeration. Tensor output canonicalization is separate.')
    path=directory/'independent-audit.json';assert not path.exists();path.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='key_parts'}))


if __name__=='__main__':main()
