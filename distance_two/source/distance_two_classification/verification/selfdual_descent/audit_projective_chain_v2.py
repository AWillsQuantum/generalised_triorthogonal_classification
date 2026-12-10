"""Independent projective descent ancestry, incidence, extraction and full keys."""
import argparse
import hashlib
import json
from math import factorial
from pathlib import Path

from audit_actual import D2,HERE,WORKER,full_keys,lines,physical,read,rref,sha
from audit import isotropic


def admissible_count(rows,n):
    labels=[tuple((row>>j)&1 for row in rows) for j in range(n)]
    assert len(set(labels))==n
    differences={tuple(a^b for a,b in zip(x,y,strict=True)) for i,x in enumerate(labels) for y in labels[i+1:]}
    assert (0,)*len(rows) not in differences
    return (1<<len(rows))-1-len(differences)


def independent_projective_keys(n,k,rows):
    reference=D2/f'verification/selfdual-seeds/n{n}/q{k:02}-ledger.jsonl'
    cache=HERE/f'full-keys-n{n}-q{k}.json'
    if not reference.exists() or not cache.exists():
        return full_keys([(n,[(1<<n)-1],row['logical_rows']) for row in rows],HERE/f'projective-chain-fullkeys-n{n}-q{k}.json'),None
    source=lines(reference);proof=read(reference.with_suffix('.proof.json'));assert proof['ledger_sha256']==sha(reference)
    certified=read(cache)
    payload=''.join(' '.join(map(str,[n,1,k,(1<<n)-1,*row['logical_rows']]))+'\n' for row in source)
    assert certified['inputs']==dict(payload_sha256=hashlib.sha256(payload.encode()).hexdigest(),worker_sha256=sha(WORKER))
    assert len(certified['records'])==len(source)
    lookup={rref(row['logical_rows']+[(1<<n)-1]):key for row,key in zip(source,certified['records'],strict=True)}
    assert len(lookup)==len(source)
    keys=[];missing=[];missing_indices=[]
    for i,row in enumerate(rows):
        key=lookup.get(rref(row['logical_rows']+[(1<<n)-1]));keys.append(key)
        if key is None:missing.append((n,[(1<<n)-1],row['logical_rows']));missing_indices.append(i)
    if missing:
        fresh=full_keys(missing,HERE/f'projective-chain-unmatched-n{n}-q{k}.json')
        for i,key in zip(missing_indices,fresh,strict=True):keys[i]=key
    return keys,dict(full_ledger_sha256=sha(reference),independent_key_cache_sha256=sha(cache),
                     exact_physical_subspaces_matched=len(rows)-len(missing),fresh_full_graphs=len(missing))


def main():
    p=argparse.ArgumentParser();p.add_argument('ledger',type=Path);p.add_argument('--full-seed',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();assert not a.output.exists()
    seed=lines(a.full_seed);seedproof=read(a.full_seed.with_suffix('.proof.json'));n=seedproof['n'];unit=(1<<n)-1
    assert seedproof['k']==n//2-1 and seedproof['ledger_sha256']==sha(a.full_seed)
    assert sum(x['orbit_size'] for x in seed)==seedproof['mass']==isotropic(n//2-1,n//2-1)
    seedkeys=full_keys([(n,[unit],x['logical_rows']) for x in seed],HERE/f'full-keys-n{n}-q{n//2-1}.json')
    assert len({tuple(x['key_words']) for x in seedkeys})==len(seed)
    assert all(x['automorphism_order']==y['automorphism_group_order'] and x['orbit_size']*x['automorphism_order']==factorial(n) for x,y in zip(seed,seedkeys,strict=True))
    levels=[]
    def visit(path):
        proof=read(path.with_suffix('.proof.json'));k=proof['k'];domain=proof['domain'];source=domain['source']
        assert proof['schema']=='d2-projective-descent-complete-v1' and proof['n']==n and proof['check_rows']==[unit]
        assert sha(path)==proof['ledger_sha256']
        if domain['mode']=='seed':
            assert source['ledger_sha256']==sha(a.full_seed) and source['proof_sha256']==sha(a.full_seed.with_suffix('.proof.json'))
            assert not source['source_projective_only'] and source['source_k']==k==n//2-1
            parent=seed;expected=sum(x['orbit_size'] for x in seed if physical(n,[unit],x['logical_rows'])[0]);incidence=divisor=None
        else:
            parent_path=path.parent/source['parent_file']
            assert parent_path.name==f'q{k+1:02}-ledger.jsonl' and source['ledger_sha256']==sha(parent_path)
            assert source['proof_sha256']==sha(parent_path.with_suffix('.proof.json')) and source['source_projective_only'] and source['source_k']==k+1
            parent=visit(parent_path);divisor=(1<<(n-2-2*k))-1;assert divisor>0
            incidence=sum(row['orbit_size']*admissible_count(row['logical_rows'],n) for row in parent)
            assert incidence%divisor==0;expected=incidence//divisor
        assert proof['weighted_parent_incidence']==incidence and proof['child_upper_extension_count']==divisor
        assert proof['expected_projective_mass']==expected and proof['input_orbits']==len(parent)
        combined={};start=0
        for item in proof['parts']:
            part=path.parent/item['output'];receipt_path=path.parent/item['receipt'];receipt=read(receipt_path)
            assert sha(part)==item['output_sha256']==receipt['output_sha256'] and sha(receipt_path)==item['receipt_sha256']
            identity=receipt['inputs'];assert identity['domain']==domain and identity['start']==start and identity['count']>0
            batch=parent[start:start+identity['count']];assert len(batch)==identity['count'];start+=len(batch)
            payload=''.join(' '.join(map(str,row['logical_rows']))+'\n' for row in batch)
            assert hashlib.sha256(payload.encode()).hexdigest()==identity['payload_sha256']
            outputs=lines(part);footer=outputs.pop();projective=[row for row in batch if physical(n,[unit],row['logical_rows'])[0]]
            assert footer['kind']=='projective_complete' and footer['input_orbits']==len(batch)
            assert footer['input_projective_orbits']==len(projective) and footer['input_projective_mass']==sum(x['orbit_size'] for x in projective)
            assert footer['support_order']==factorial(n) and footer['distinct_projective_orbits']==len(outputs)
            if domain['mode']=='down':
                assert footer['admissible_functionals']==sum(admissible_count(x['logical_rows'],n) for x in batch)
                assert footer['weighted_incidence']==sum(x['orbit_size']*admissible_count(x['logical_rows'],n) for x in batch)
            last=None
            for row in outputs:
                key=tuple(row['key']);assert last is None or last<key;last=key
                old=combined.setdefault(key,row);assert old['orbit_size']==row['orbit_size']
        assert start==len(parent)
        rows=lines(path);assert rows==[combined[key] for key in sorted(combined)]
        assert len(rows)==proof['projective_orbits'] and sum(x['orbit_size'] for x in rows)==proof['projective_mass']==expected
        keys,reference=independent_projective_keys(n,k,rows)
        assert len({tuple(key['key_words']) for key in keys})==len(rows)
        raw=[];zero=0
        for row,key in zip(rows,keys,strict=True):
            assert row['kind']=='projective_orbit' and len(row['logical_rows'])==k
            assert row['automorphism_order']==key['automorphism_group_order'] and row['orbit_size']*row['automorphism_order']==factorial(n)
            valid,intrinsic,coefficient=physical(n,[unit],row['logical_rows']);assert valid
            if intrinsic:raw.append(dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=intrinsic,d_Z=2,error_coefficient=coefficient,
                orbit_size=row['orbit_size'],logical_rows=row['logical_rows'],check_rows=[unit]))
            else:zero+=1
        raw_path=path.parent/f'q{k:02}-raw.jsonl';assert sha(raw_path)==proof['raw_sha256'];observed=lines(raw_path);census=observed.pop()
        assert observed==raw and census==proof['census']
        expected_census=dict(kind='projective_census',coverage='all_projective_unit_isotropic_orbits',n=n,k=k,r=1,quotient_dimension=n-2,
            projective_representatives=len(rows),weighted_projective=expected,nonzero_representatives=len(raw),weighted_nonzero=sum(x['orbit_size'] for x in raw))
        assert census==expected_census
        levels.append(dict(n=n,k=k,projective_orbits=len(rows),zero_output_orbits_retained=zero,projective_mass=expected,
                           upper_extension_count=divisor,independent_reference=reference,ledger_sha256=sha(path),proof_sha256=sha(path.with_suffix('.proof.json'))))
        return rows
    visit(a.ledger)
    result=dict(status='PASS',source_sha256=sha(Path(__file__)),full_seed_sha256=sha(a.full_seed),levels=levels,
                scope='Complete projective orbit census; no claim that this is a full isotropic census')
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
