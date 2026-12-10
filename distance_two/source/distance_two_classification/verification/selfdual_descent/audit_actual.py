"""Independent full-word-graph audit of self-dual seeds, descent and products."""
from collections import Counter
from itertools import combinations_with_replacement
import hashlib
import json
from math import factorial, prod
import os
from pathlib import Path
import re
import subprocess
import time

from audit import isotropic, rank

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
WORKER=HERE/'full-flag-keys'
ENV=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
def lines(path):return [json.loads(line) for line in path.read_text().splitlines()]


def rref(rows):
    pivots={}
    for word in rows:
        for p in sorted(pivots):
            if word>>p&1:word^=pivots[p]
        if word:
            p=(word&-word).bit_length()-1
            for q in pivots:
                if pivots[q]>>p&1:pivots[q]^=word
            pivots[p]=word
    return tuple(pivots[p] for p in sorted(pivots))


def full_keys(flags, cache):
    payload=''.join(' '.join(map(str,[n,len(h),len(l),*h,*l]))+'\n' for n,h,l in flags)
    identity=dict(payload_sha256=hashlib.sha256(payload.encode()).hexdigest(),worker_sha256=sha(WORKER))
    if cache.exists():
        saved=read(cache);assert saved['inputs']==identity
        return saved['records']
    start=time.monotonic()
    run=subprocess.run([str(WORKER)],input=payload,text=True,capture_output=True,check=True,env=ENV)
    values=[json.loads(s) for s in run.stdout.splitlines()];assert len(values)==len(flags)
    cache.write_text(json.dumps(dict(inputs=identity,records=values,elapsed_seconds=time.monotonic()-start))+'\n')
    return values


def physical(n,h,l):
    rows=h+l;k=len(l)
    assert all(0<v<1<<n for v in rows) and rank(rows)==len(rows)
    assert all((a&b&c).bit_count()%2==0 for a in h for b,c in combinations_with_replacement(rows,2))
    syndromes=Counter(sum(((v>>j)&1)<<i for i,v in enumerate(h)) for j in range(n));assert 0 not in syndromes
    columns={tuple((v>>j)&1 for v in rows) for j in range(n)}
    projective=len(columns)==n
    pairs=list(combinations_with_replacement(l,2))
    intrinsic=rank(sum(((v&a&b).bit_count()%2)<<j for j,(a,b) in enumerate(pairs)) for v in l)
    coefficient=sum(m*(m-1)//2 for m in syndromes.values())
    return projective,intrinsic,coefficient


def independent_catalogue(n):
    path=D2/f'baseline/selfdual_descent/catalogues/{n}.magma'
    text=re.split(r'codes\s*:=',path.read_text())[-1]
    codes=re.findall(r'LinearCode\s*<\s*GF\(2\)\s*,\s*'+str(n)+r'\s*\|(.*?)>',text,re.S)
    output=[]
    for code in codes:
        vectors=[]
        for bits in re.findall(r'\[\s*GF\(2\)\s*\|([^\]]+)\]',code):
            entries=[int(s.strip()) for s in bits.split(',')];assert len(entries)==n and set(entries)<={0,1}
            vectors.append(sum(v<<j for j,v in enumerate(entries)))
        assert len(vectors)==n//2==rank(vectors)
        assert all((a&b).bit_count()%2==0 for a,b in combinations_with_replacement(vectors,2))
        assert rank(vectors+[(1<<n)-1])==n//2
        output.append(rref(vectors))
    assert output
    return path,output


def unit(n,k):
    directory=D2/f'verification/selfdual-seeds/n{n}'
    ledger=directory/f'q{k:02}-ledger.jsonl';proof_path=ledger.with_suffix('.proof.json');proof=read(proof_path)
    raw_path=directory/f'q{k:02}-raw.jsonl';raw=lines(raw_path);census=raw.pop();records=lines(ledger)
    assert proof['ledger_sha256']==sha(ledger) and proof['raw_sha256']==sha(raw_path) and proof['census']==census
    assert proof['mass']==isotropic(n//2-1,k)==census['weighted_subspaces']
    assert proof['orbits']==len(records)==census['representatives'] and sum(x['orbit_size'] for x in records)==proof['mass']
    assert len({tuple(x['key']) for x in records})==len(records)
    flags=[(n,[(1<<n)-1],x['logical_rows']) for x in records]
    keys=full_keys(flags,HERE/f'full-keys-n{n}-q{k}.json')
    assert len({tuple(x['key_words']) for x in keys})==len(keys)
    expected_raw=[];projective=weighted_projective=0
    for record,key in zip(records,keys,strict=True):
        assert record['automorphism_order']==key['automorphism_group_order']
        assert record['automorphism_order']*record['orbit_size']==factorial(n)
        is_projective,intrinsic,coefficient=physical(n,[(1<<n)-1],record['logical_rows'])
        assert len(record['logical_rows'])==k
        if is_projective:
            projective+=1;weighted_projective+=record['orbit_size']
            if intrinsic:
                expected_raw.append(dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=intrinsic,d_Z=2,
                    error_coefficient=coefficient,orbit_size=record['orbit_size'],logical_rows=record['logical_rows'],check_rows=[(1<<n)-1]))
    assert raw==expected_raw and census['projective_representatives']==projective and census['weighted_projective']==weighted_projective
    assert census['nonzero_representatives']==len(raw) and census['weighted_nonzero']==sum(x['orbit_size'] for x in raw)
    parts=directory/f'q{k:02}-parts';merged={};ranges=[]
    for name,binding in proof['part_inventory'].items():
        path=parts/name;receipt_path=path.with_suffix('.receipt.json');receipt=read(receipt_path)
        assert sha(path)==binding['stdout_sha256']==receipt['sha256'] and sha(receipt_path)==binding['receipt_sha256']
        ranges.append((receipt['inputs']['start'],receipt['inputs']['count']))
        batch=lines(path);footer=batch.pop();assert footer['distinct']==len(batch)
        for row in batch:
            old=merged.setdefault(tuple(row['key']),row);assert old['orbit_size']==row['orbit_size']
    end=0
    for start,count in sorted(ranges):assert start==end;end+=count
    assert records==[merged[key] for key in sorted(merged)]
    if k==n//2-1:
        catalogue,codes=independent_catalogue(n)
        assert proof['source']['catalogue_sha256']==sha(catalogue)
        assert {rref([*x['logical_rows'],(1<<n)-1]) for x in records}==set(codes)
        assert end==len(codes)
    else:
        parent=directory/f'q{k+1:02}-ledger.jsonl'
        assert proof['source']['parent_ledger_sha256']==sha(parent)
        assert proof['source']['parent_proof_sha256']==sha(parent.with_suffix('.proof.json'))
        assert end==len(lines(parent))
    old_comparison=None
    if n==26:
        old=D2/f'results/engaging/26-unit-fast-layers-3710647c1f344b6b/raw-cache/n26-r1-a34a05dec8adf00e/q{k:02}.jsonl'
        prior=lines(old);assert prior.pop()==census
        previous_keys=full_keys([(n,[(1<<n)-1],x['logical_rows']) for x in prior],HERE/f'old-candidate-keys-n{n}-q{k}.json')
        expected={tuple(key['key_words']):(record['orbit_size'],physical(n,[(1<<n)-1],record['logical_rows'])[1]) for record,key in zip(records,keys,strict=True) if physical(n,[(1<<n)-1],record['logical_rows'])[0] and physical(n,[(1<<n)-1],record['logical_rows'])[1]}
        actual={tuple(key['key_words']):(row['orbit_size'],row['intrinsic_k']) for key,row in zip(previous_keys,prior,strict=True)}
        assert expected==actual
        old_comparison=dict(path=str(old.relative_to(D2)),sha256=sha(old),candidate_orbits=len(prior),full_census_equal=True)
    return dict(n=n,k=k,full_orbits=len(records),projective_orbits=projective,nonzero_orbits=len(raw),mass=proof['mass'],
        proof_sha256=sha(proof_path),ledger_sha256=sha(ledger),full_key_cache_sha256=sha(HERE/f'full-keys-n{n}-q{k}.json'),
        old_raw_comparison=old_comparison)


def saturated(n):
    directory=D2/f'results/saturated-n{n}'
    if not (directory/'summary.json').exists():return None
    summary=read(directory/'summary.json');catalogue=read(directory/'small-catalogues.json')
    assert sha(directory/'small-catalogues.json')==summary['inputs']['small_catalogues_sha256']
    classes=catalogue['classes'];catalogue_checks=[]
    for size_string,codes in classes.items():
        size=int(size_string)
        if size==2:assert codes==[[3]];continue
        flags=[]
        for code in codes:
            assert rank(code)==size//2 and all((a&b).bit_count()%2==0 for a,b in combinations_with_replacement(code,2))
            unit=(1<<size)-1;basis=[unit];logical=[]
            for row in code:
                if rank(basis+[row])>len(basis):basis.append(row);logical.append(row)
            assert len(logical)==size//2-1
            flags.append((size,[unit],logical))
        keys=full_keys(flags,HERE/f'small-catalogue-full-keys-n{size}.json')
        assert len({tuple(key['key_words']) for key in keys})==len(codes)
        mass=sum(factorial(size)//key['automorphism_group_order'] for key in keys)
        assert mass==isotropic(size//2-1,size//2-1)
        catalogue_checks.append(dict(n=size,classes=len(codes),mass=mass))
    all_flags=[];groups=[];overlaps=[];all_proofs=[]
    for index,digest in summary['proof_sha256'].items():
        proof_path=directory/'proofs'/f'level-{int(index):06}.json';assert sha(proof_path)==digest
        proof=read(proof_path);task=proof['inputs']['task'];h=task['check_rows'];k=task['k']
        assert task['n']==n and k+len(h)==n//2
        assert proof['inputs']['theorem_sha256']==sha(HERE/'MAXIMUM_N.md')
        fibres={}
        for j in range(n):
            s=sum(((v>>j)&1)<<i for i,v in enumerate(h));assert s
            fibres.setdefault(s,[]).append(j)
        assert proof['fibres']==[fibres[s] for s in sorted(fibres)]
        sizes=list(map(len,proof['fibres']));expected=prod(isotropic(b//2-1,b//2-1) for b in sizes) if all(b%2==0 for b in sizes) else 0
        assert expected==proof['exact_mass']==proof['census']['weighted_subspaces']==sum(row['orbit_size'] for row in proof['orbits'])
        for record in proof['orbits']:
            projective,intrinsic,coefficient=physical(n,h,record['logical_rows'])
            for positions in proof['fibres']:
                mask=sum(1<<j for j in positions);full=h+record['logical_rows'];projection=[v&mask for v in full]
                assert rank(projection)==len(positions)//2 and rank(projection+full)==len(full)
        offset=len(all_flags);all_flags.extend((n,h,row['logical_rows']) for row in proof['orbits']);groups.append((proof,offset,len(all_flags)))
        all_proofs.append(proof)
    keys=full_keys(all_flags,HERE/f'saturated-n{n}-full-keys.json')
    for proof,start,stop in groups:
        blockkeys=keys[start:stop];assert len({tuple(x['key_words']) for x in blockkeys})==len(blockkeys)
        support_orders=set()
        for row,key in zip(proof['orbits'],blockkeys,strict=True):
            assert row['automorphism_order']==key['automorphism_group_order'];support_orders.add(row['automorphism_order']*row['orbit_size'])
        assert len(support_orders)<=1
        task=proof['inputs']['task'];h=task['check_rows'];k=task['k']
        pattern=f'**/raw-cache/{task["check_space_id"]}/q{k:02}.jsonl'
        candidates=list((D2/'results/engaging').glob(pattern))
        if candidates:
            old=candidates[0];records=lines(old);census=records.pop();assert census==proof['census']
            prior_keys=full_keys([(n,h,x['logical_rows']) for x in records],HERE/f'overlap-n{n}-task{task["index"]}.json')
            expected={tuple(key['key_words']):(row['orbit_size'],physical(n,h,row['logical_rows'])[1]) for row,key in zip(proof['orbits'],blockkeys,strict=True) if physical(n,h,row['logical_rows'])[0] and physical(n,h,row['logical_rows'])[1]}
            actual={tuple(key['key_words']):(row['orbit_size'],row['intrinsic_k']) for row,key in zip(records,prior_keys,strict=True)}
            assert actual==expected
            overlaps.append(dict(task=task['index'],path=str(old.relative_to(D2)),sha256=sha(old),candidate_orbits=len(records)))
    return dict(n=n,tasks=len(groups),full_orbits=len(all_flags),small_catalogue_checks=catalogue_checks,
                summary_sha256=sha(directory/'summary.json'),overlapping_old_raw=overlaps)


def main():
    start=time.monotonic();reports=[]
    for n,k in [(26,12),(26,11),(28,13),(28,12),(30,14)]:
        report=unit(n,k);reports.append(report);print(json.dumps(report),flush=True)
    products=[]
    for n in (28,30):
        report=saturated(n)
        if report:products.append(report);print(json.dumps(dict(n=n,saturated_tasks=report['tasks'],overlaps=len(report['overlapping_old_raw']))),flush=True)
    result=dict(status='PASS',source_sha256=sha(Path(__file__)),independent_full_word_worker_sha256=sha(WORKER),
                unit_levels=reports,saturated_products=products,elapsed_seconds=time.monotonic()-start)
    target=HERE/'actual-audit.json';assert not target.exists();target.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
