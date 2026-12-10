"""Certify whole logical tasks dominated by earlier alternating-form witnesses."""
import argparse
from collections import Counter
from functools import reduce
import hashlib
import json
from math import comb, prod
from operator import or_, xor
from pathlib import Path

D2 = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unit_coefficients(rows, n):
    pivots = {}
    for i, word in enumerate(rows):
        combination = 1 << i
        while word:
            bit = word.bit_length()
            if bit not in pivots:
                pivots[bit] = (word, combination)
                break
            mask, coeff = pivots[bit]
            word ^= mask
            combination ^= coeff
    assert len(pivots) == len(rows)
    unit = (1 << n) - 1
    target, coefficient = unit, 0
    while target:
        pivot = pivots.get(target.bit_length())
        if pivot is None:
            return None
        target ^= pivot[0]
        coefficient ^= pivot[1]
    assert reduce(xor,(row for i,row in enumerate(rows) if coefficient >> i & 1),0)==unit
    return coefficient


def gl(q):
    return prod((1<<q)-(1<<i) for i in range(q))


def mass_and_witnesses(artifact):
    assert artifact['schema']=='d2-alternating-form-mass-audit-v1' and artifact['status']=='PASS'
    for name, digest in artifact['sources'].items():
        assert sha(D2/name)==digest, name
    certificate=json.loads((D2/'results/through27-certification.json').read_bytes())
    assert certificate['complete_within_scope'] and certificate['maximum_input_length']==27
    frontier=json.loads((D2/'results/frontier-through27.json').read_bytes())
    prior={(c['output_id'],c['n'],c['N'],c['w']) for c in frontier['protocols']}
    identities=set()
    masses=Counter()
    witnesses={}
    for record in artifact['records']:
        q=record['q']; key=(q,tuple(record['group']['words']))
        assert key not in identities and record['output_id'] not in witnesses
        identities.add(key)
        assert (record['output_id'],record['n'],record['N'],record['w']) in prior
        assert record['n']<=27 and record['N']==record['w']==q+1
        assert gl(q)==record['group']['group_order']*record['orbit_mass']
        masses[q]+=record['orbit_mass']
        witnesses[record['output_id']]=record
    maximum=0
    for k,level in enumerate(artifact['levels']):
        assert level['k']==k
        represented=1+sum(mass*(prod((1<<k)-(1<<i) for i in range(q))//gl(q)) for q,mass in masses.items() if q<=k)
        assert level['represented_forms']==represented and level['total_forms']==1<<comb(k,3)
        if represented!=level['total_forms']:
            break
        maximum=k
    return maximum,witnesses


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('domain','selection','mass','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--length',type=int,required=True)
    parser.add_argument('--partial-frontier',type=Path)
    args=parser.parse_args()
    assert __debug__ and args.length>=28 and not args.output.exists()
    maximum,witnesses=mass_and_witnesses(json.loads(args.mass.read_bytes()))
    domain=json.loads(args.domain.read_bytes());selection=json.loads(args.selection.read_bytes())
    domain_hash=sha(args.domain)
    assert selection['manifest_sha256']==domain_hash
    checks={h['id']:h for h in domain['check_spaces'] if h['n']==args.length}
    retained=set()
    chosen={}
    for i in selection['task_indices']:
        t=domain['tasks'][i]
        assert t['index']==i
        if t['n']!=args.length:
            continue
        assert i not in retained
        retained.add(i)
        if t['k']>maximum:
            continue
        h=checks[t['check_space_id']]
        assert all(h[key]==t[key] for key in ('n','r','check_rows'))
        coeff=unit_coefficients(h['check_rows'],h['n'])
        if coeff is not None:
            assert reduce(or_,h['check_rows'],0)==(1<<h['n'])-1
            chosen[i]=dict(check_space_id=h['id'],k=t['k'],unit_coefficients=coeff)
    coverage=None
    if args.partial_frontier:
        partial=json.loads(args.partial_frontier.read_bytes())
        assert partial['domain_sha256']==domain_hash
        missing=set(partial['coverage'][str(args.length)]['missing_tasks'])
        assert missing<=retained
        scoped=missing.intersection(chosen)
        checked=0
        for idx,row in chosen.items():
            if idx in missing:
                continue
            entry=partial['receipt_inventory'][str(idx)][0]
            path=Path(entry['path'])
            if not path.is_absolute() and path.parts[0]==D2.name:
                path=D2.parent/path
            assert sha(path)==entry['sha256']
            actual=json.loads(path.read_bytes())
            assert actual['inputs']['task']==domain['tasks'][idx]
            for c in actual['candidates']:
                w=witnesses[c['output_id']]
                assert c['d_Z']==2 and c['n']>w['n'] and c['w']>=w['w'] and c['N']>=w['N']
                checked+=1
        coverage=dict(partial_frontier_sha256=sha(args.partial_frontier),ordinary_missing=len(missing),
                      additional_dominated_tasks=sorted(scoped),still_open_for_pareto=len(missing-scoped),
                      independently_cross_checked_enumerated_candidates=checked)
    result=dict(schema='d2-alternating-pareto-dominance-v1',length=args.length,maximum_saturated_dimension=maximum,
                source_sha256=sha(Path(__file__)),domain_sha256=domain_hash,selection_sha256=sha(args.selection),mass_sha256=sha(args.mass),
                certified_through27_frontier_sha256=sha(D2/'results/frontier-through27.json'),
                retained_tasks=len(retained),dominated_tasks=len(chosen),tasks=chosen,partial_interval=coverage,
                proof='For u=1 in H and x,y in G, the check triple constraint gives T(x,x,y)=<x,y>=<x*y,u>=0. The tensor is alternating and descends to a radical-free alternating tensor in dimension q<=k. At the last input, the full restricted generator rank is N and the suffix check rank is 1, giving live rank N+1-r=k+1. Every earlier representative has N=w=q+1 and a strictly smaller n. The zero tensor is outside the classification.')
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(len(chosen),len(retained),coverage and coverage['still_open_for_pareto'],flush=True)


if __name__=='__main__':
    main()
