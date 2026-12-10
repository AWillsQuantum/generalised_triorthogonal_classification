"""Certify early alternating dominators on a complete high-rank check-space level."""
from collections import Counter
from functools import reduce
from itertools import combinations_with_replacement
import argparse
import json
from operator import or_, xor
from pathlib import Path

from propose_logical_pruning import coordinates, nullspace
from shortened_check_domain import ROOT, read, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('level',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    cert=args.level/'audit.json'
    domain=read(cert);raw=args.level/'classes.jsonl'
    assert domain['status']=='PASS' and 'native_output_sha256' in domain and sha(raw)==domain['classes_sha256']
    n,r=domain['n'],domain['r'];unit=(1<<n)-1
    mass=ROOT/'verification/alternating_mass/audit-through8.json'
    independent=ROOT/'verification/alternating_mass/independent-group-orders-through8.json'
    m=read(mass)
    assert read(independent)['mass_audit_sha256']==sha(mass) and m['status']=='PASS' and all(v['saturated'] for v in m['levels'])
    assert len(m['records'])==31 and all(x['n']<=27<n and x['N']==x['w']==x['q']+1 for x in m['records'])
    witnesses=[];dimensions=Counter();outside=[]
    for line in raw.open():
        h=json.loads(line)
        if reduce(or_,h,0)!=unit:continue
        labels=[sum(((v>>j)&1)<<i for i,v in enumerate(h)) for j in range(n)]
        if len(set(labels))==n:continue
        v=nullspace([a&b for a,b in combinations_with_replacement(h,2)],n)
        qmax=len(v)-len(h)
        products=[x&y for x,y in combinations_with_replacement(v,2)]
        # If B_1 lies in span(B_h) on the ambient allowed logical space,
        # every admissible pair of logical rows is orthogonal.
        forms=[sum(((z&mask).bit_count()%2)<<i for i,z in enumerate(products)) for mask in [*h,unit]]
        coeff=coordinates(forms[-1],forms[:-1])
        if qmax>8 or coeff is None:
            outside.append(h);continue
        difference=unit^reduce(xor,(row for i,row in enumerate(h) if coeff>>i&1),0)
        assert all((difference&vprod).bit_count()%2==0 for vprod in products)
        witnesses.append(dict(check_rows=h,ambient_allowed_basis=v,check_combination=coeff,intrinsic_dimension_upper_bound=qmax))
        dimensions[qmax]+=1
    assert len(witnesses)+len(outside)==domain['distance_two_eligible']
    report=dict(status='PASS',n=n,r=r,check_classes=domain['classes'],eligible=domain['distance_two_eligible'],
                alternating_with_earlier_dominators=len(witnesses),remaining_checks=outside,
                all_dominated=not outside,upper_bound_distribution=dimensions,witnesses=witnesses,
                check_domain_sha256=sha(cert),alternating_mass_sha256=sha(mass),
                independent_mass_sha256=sha(independent),through27_sha256=sha(ROOT/'results/through27-certification.json'),
                logical_space_source_sha256=sha(ROOT/'analysis/propose_logical_pruning.py'),source_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(n,r,len(witnesses),len(outside),flush=True)


if __name__=='__main__':main()
