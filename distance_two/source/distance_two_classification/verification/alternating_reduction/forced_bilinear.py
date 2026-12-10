"""Certify nonunit check spaces whose mixed constraints force every output tensor to alternate."""
from collections import Counter
from itertools import combinations_with_replacement
from pathlib import Path
import argparse
import json
import sys

from indexed_unit_checks import D2,read,sha

sys.path.insert(0,str(D2/'analysis'))
from propose_logical_pruning import basis, coordinates, nullspace


def linear_combination(words,coefficients):
    value=0
    for i,w in enumerate(words):
        if coefficients>>i&1:value^=w
    return value


def annihilates_products(vector, rows):
    # A native physical row x lies in V. All inner products x * vector lie
    # in V-perp exactly when the bilinear form vanishes on all of V.
    return all((x&y&vector).bit_count()%2==0 for x,y in combinations_with_replacement(rows,2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    n=32;unit=(1<<n)-1
    root=D2/'data/selected32-complete'
    selection=read(root/'publication.json')
    priorfile=D2/'results/n32-unit-containing-nonunit-dominance.json'
    known=read(priorfile)
    assert known['status']=='PASS' and (known['n'],known['dominated_tasks'])==(32,3150)
    assert known['evidence'][str((root/'groups.jsonl').relative_to(D2))]==sha(root/'groups.jsonl')
    inventory_path=D2/'verification/projective_nonunit/n32-mixed-1314.json'
    inventory=read(inventory_path)
    assert inventory['status']=='PASS' and inventory['n']==n
    flags=positive_tasks=extra_count=0;by_rank=Counter();marked=[];seen=set();raw_digests={}
    prior={row['check']['id']:set(row['retained_task_indices']) for row in known['groups']}
    existing=set()
    for line in (root/'groups.jsonl').open():
        group=json.loads(line)
        check=group['check_space'];checks=check['check_rows'];r=len(checks)
        tasks={t['task']['index'] for t in group['task_packets']}
        assert not (seen&tasks)
        seen.update(tasks)
        if r==1:continue
        equations=[a&b for a,b in combinations_with_replacement(checks,2)]
        V=nullspace(equations,n)
        assert len(V)+len(basis(equations))==n
        products=basis([a&b for a,b in combinations_with_replacement(V,2)])
        forms=[sum(((z&p).bit_count()%2)<<i for i,p in enumerate(products)) for z in [*checks,unit]]
        coeff=coordinates(forms[-1],forms[:-1])
        if coeff is None:
            assert check['id'] not in prior
            continue
        h=linear_combination(checks,coeff)
        assert annihilates_products(unit^h,V)
        for v in V:
            assert coordinates(v&(unit^h),equations) is not None
        standard=check['id'] in prior
        if standard:
            assert tasks==prior[check['id']]
            existing.add(check['id'])
        else:
            assert coordinates(unit,checks) is None
            extra_count+=len(tasks)
            for i in tasks:
                if str(i) not in inventory['tasks']:continue
                path,digest,count=inventory['tasks'][str(i)]
                if count==0:continue
                source=D2/path
                assert sha(source)==digest
                raw_digests[path]=digest;positive_tasks+=1
                rows=0
                for physical_line in source.open():
                    physical=json.loads(physical_line)
                    if physical['kind']!='raw_candidate':continue
                    L=physical['logical_rows']
                    assert physical['n']==n and physical['check_rows']==checks and len(L)==physical['k']
                    assert all((a&b).bit_count()%2==0 for a,b in combinations_with_replacement(L,2))
                    rows+=1
                assert rows==count
                flags+=rows
        by_rank[r]+=len(tasks)
        marked.append(dict(check_id=check['id'],check_rows=checks,coefficient=coeff,
            unit_in_check_space=standard,allowed_row_dimension=len(V),retained_task_indices=sorted(tasks)))
    assert set(prior)==existing and sum(by_rank.values())==known['dominated_tasks']+extra_count
    assert len(seen)==selection['retained_tasks']
    sources=[priorfile,inventory_path,root/'groups.jsonl',Path(__file__),D2/'analysis/propose_logical_pruning.py',
             Path(__file__).with_name('STRICT_EVEN.md'),Path(__file__).with_name('PROOF.md')]
    result=dict(status='PASS',n=n,distance=2,scope='All retained nonunit tasks satisfying the certificate identity on the full mixed-linear row space.',
        dominated_tasks=sum(by_rank.values()),dominated_check_spaces=len(marked),previous_unit_tasks=known['dominated_tasks'],
        additional_tasks=extra_count,additional_check_spaces=len(marked)-len(existing),additional_known_physical_flags=flags,
        positive_additional_tasks=positive_tasks,tasks_by_rank=by_rank,groups=marked,physical_controls=raw_digests,
        evidence={str(p.resolve().relative_to(D2)):sha(p) for p in sources})
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(marked),sum(by_rank.values()),extra_count,flags,flush=True)


if __name__=='__main__':
    main()
