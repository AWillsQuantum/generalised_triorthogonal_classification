"""Classify the maximum-row stratum using self-dual codes on syndrome fibres."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, product
from math import comb, factorial, prod
from pathlib import Path
import json
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'selfdual_descent'))
from unit_level import full_mass,insert,packed,publish,sha


def independent(rows):
    pivots={}
    return [w for w in rows if insert(pivots,w)]


def complement(full,checks):
    pivots={}
    assert all(insert(pivots,w) for w in checks)
    return [row for row in full if insert(pivots,row)]


def flag_keys(worker,n,checks,k,inputs):
    payload=''.join(' '.join(map(str,rows))+'\n' for rows in inputs)
    run=subprocess.run([str(worker.resolve()),'seed',str(n),str(k),*map(str,checks)],
                       input=payload,text=True,check=True,capture_output=True)
    records=[json.loads(s) for s in run.stdout.splitlines()]
    footer=records.pop()
    assert footer['kind']=='complete' and footer['inputs']==len(inputs) and footer['distinct']==len(records)
    assert len({tuple(x['key']) for x in records})==len(records)
    assert all(x['automorphism_order']*x['orbit_size']==footer['support_order'] for x in records)
    return records,footer


def compact(word,positions):
    return sum(((word>>position)&1)<<i for i,position in enumerate(positions))


def embed(word,positions):
    return sum(((word>>i)&1)<<position for i,position in enumerate(positions))


def small_catalogues(seed,worker,output):
    # Every shorter self-dual code occurs after splitting length-two direct
    # summands from a length-26 code. The independent mass check at each
    # length also certifies the complete resulting list directly.
    proof=json.loads(seed.with_suffix('.proof.json').read_bytes())
    assert proof['ledger_sha256']==sha(seed) and proof['mass']==full_mass(26,12)
    inputs=defaultdict(list)
    for line in seed.open():
        row=json.loads(line);full=[*row['logical_rows'],(1<<26)-1]
        for n in range(26,3,-2):
            inputs[n].append(complement(full,[(1<<n)-1]))
            cols=[tuple((w>>j)&1 for w in full) for j in range(n)]
            pair=next(((i,j) for i,j in combinations(range(n),2) if cols[i]==cols[j]),None)
            if pair is None:break
            positions=[j for j in range(n) if j not in pair]
            full=independent([compact(w,positions) for w in full])
            assert len(full)==n//2-1
    catalogs={2:[[3]]};audit={}
    for n in range(4,27,2):
        rec,footer=flag_keys(worker,n,[(1<<n)-1],n//2-1,inputs[n])
        assert footer['support_order']==factorial(n)
        mass=sum(r['orbit_size'] for r in rec);assert mass==full_mass(n,n//2-1)
        catalogs[n]=[[*r['logical_rows'],(1<<n)-1] for r in rec]
        audit[n]=dict(classes=len(rec),mass=mass,source_flags=len(inputs[n]))
    data=dict(schema='d2-selfdual-small-catalogues-v1',seed_sha256=sha(seed),
              parent_proof_sha256=sha(seed.with_suffix('.proof.json')),worker_sha256=sha(worker),
              generator_sha256=sha(Path(__file__)),classes=catalogs,counts=audit)
    publish(output,packed(data))
    return catalogs


def for_task(task,catalogs,worker,provenance,output):
    n,r,k=task['n'],task['r'],task['k'];checks=task['check_rows'];assert k+r==n//2 and n%2==0
    by_syndrome=defaultdict(list)
    for j in range(n):
        syndrome=sum(((w>>j)&1)<<i for i,w in enumerate(checks))
        assert syndrome
        by_syndrome[syndrome].append(j)
    fibres=[p for s,p in sorted(by_syndrome.items())];sizes=list(map(len,fibres))
    possible=all(b%2==0 for b in sizes)
    orbits=[];choices=0
    if possible:
        choices=prod(len(catalogs[b]) for b in sizes)
        inputs=[]
        for codes in product(*(catalogs[b] for b in sizes)):
            full=[embed(w,p) for code,p in zip(codes,fibres,strict=True) for w in code]
            assert len(full)==n//2==len(independent(full))
            logical=complement(full,checks)
            assert len(logical)==k
            inputs.append(logical)
        orbits,footer=flag_keys(worker,n,checks,k,inputs)
    expected=prod(full_mass(b,b//2-1) for b in sizes) if possible else 0
    weight=sum(u['orbit_size'] for u in orbits)
    assert weight==expected
    raw=[];projective=weighted_proj=0
    for u in orbits:
        rows=u['logical_rows'];assert len(rows)==k
        allrows=checks+rows
        cols=[tuple((w>>j)&1 for w in allrows) for j in range(n)]
        if len(set(cols))<n:continue
        projective+=1;weighted_proj+=u['orbit_size']
        pairs=[a&b for i,a in enumerate(rows) for b in rows[i:]]
        d=len(independent([sum((((a&bc).bit_count()&1)<<i) for i,bc in enumerate(pairs)) for a in rows]))
        if not d:continue
        coeff=sum(comb(b,2) for b in sizes);assert coeff>0
        raw.append(dict(kind='raw_candidate',n=n,r=r,k=k,check_rows=checks,logical_rows=rows,
                        intrinsic_k=d,d_Z=2,error_coefficient=coeff,orbit_size=u['orbit_size']))
    equations=[a&b for i,a in enumerate(checks) for b in checks[i:]]
    quotient=n-len(independent(equations))-r
    census=dict(kind='census',mode='orbits',n=n,r=r,k=k,quotient_dimension=quotient,representatives=len(orbits),
                weighted_subspaces=weight,projective_representatives=projective,weighted_projective=weighted_proj,
                nonzero_representatives=len(raw),weighted_nonzero=sum(x['orbit_size'] for x in raw))
    ident=dict(**provenance,task=task)
    proof=dict(schema='d2-maximal-block-census-v1',inputs=ident,fibres=fibres,assignments=choices,
               exact_mass=expected,census=census,orbits=orbits,raw_candidates=raw)
    f=output/'proofs'/f'level-{task["index"]:06}.json';publish(f,packed(proof))
    if not raw:
        result=dict(schema='d2-logical-task-result-v1',inputs=dict(task=task,domain_sha256=ident['domain_sha256'],
                    mode='orbits',worker_sha256=ident['worker_sha256'],execution=dict(kind='maximum-row-syndrome-block-decomposition')),
                    census=census,candidates=[],block_census_proof_sha256=sha(f))
        publish(output/f'task-{task["index"]:06}-orbits.json',packed(result))
    return task['index'],len(raw),sha(f)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path);p.add_argument('selection',type=Path);p.add_argument('length',type=int)
    p.add_argument('directory',type=Path);p.add_argument('--seed',type=Path,required=True);p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    assert __debug__ and a.length%2==0 and 8<=a.length<=32
    domain=json.loads(a.domain.read_bytes());selection=json.loads(a.selection.read_bytes())
    domain_sha=sha(a.domain);assert selection['manifest_sha256']==domain_sha
    tasks=[t for i in selection['task_indices'] if (t:=domain['tasks'][i])['n']==a.length and t['k']+t['r']==a.length//2 and t['r']>=2]
    del domain
    a.directory.mkdir(parents=True,exist_ok=True);(a.directory/'proofs').mkdir(exist_ok=True)
    c=a.directory/'small-catalogues.json'
    catalogues=small_catalogues(a.seed,a.worker,c)
    build=a.worker.with_suffix('.build.json');assert json.loads(build.read_bytes())['binary_sha256']==sha(a.worker)
    prov=dict(domain_sha256=domain_sha,worker_sha256=sha(a.worker),build_sha256=sha(build),
              selection_sha256=sha(a.selection),small_catalogues_sha256=sha(c),algorithm_sha256=sha(Path(__file__)),
              theorem_sha256=sha(D2/'verification/selfdual_descent/MAXIMUM_N.md'))
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        evidence=list(pool.map(lambda t:for_task(t,catalogues,a.worker,prov,a.directory),tasks))
    summary=dict(length=a.length,completed_raw=len(evidence),zero_candidate_tasks=sum(not count for _,count,_ in evidence),
                 candidates=sum(count for _,count,_ in evidence),nonempty={i:count for i,count,_ in evidence if count},
                 proof_sha256={i:h for i,_,h in evidence},inputs=prov)
    publish(a.directory/'summary.json',packed(summary))
    print({k:v for k,v in summary.items() if k not in ('inputs','proof_sha256')},flush=True)


if __name__=='__main__':
    main()
