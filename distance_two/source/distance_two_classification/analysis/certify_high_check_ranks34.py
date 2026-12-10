"""Seal Pareto coverage at all check ranks ten and higher through length 34's rank interval."""
import argparse
from itertools import combinations_with_replacement
import json
from pathlib import Path

from propose_logical_pruning import coordinates, nullspace
from shortened_check_domain import ROOT, read, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    path=parser.parse_args().output
    assert __debug__ and not path.exists()
    refs={}
    totals={}
    additional=[]
    method=ROOT/'METHOD.md'
    for r in (10,11,12):
        folder=ROOT/'results'/f'check-shorten34-r{r}'
        cert=folder/'audit.json';raw=folder/'classes.jsonl';d=read(cert)
        assert d['status']=='PASS' and d['n']==34 and d['r']==r and sha(raw)==d['classes_sha256']
        assert sha(folder/'unrestricted.jsonl')==d['native_output_sha256']
        refs[str(cert.relative_to(ROOT))]=sha(cert)
        totals[r]=[d['classes'],d['distance_two_eligible']]
        if r==12:
            assert d['classes']==0
            continue
        stage=folder/'earlier-dominance.json';rec=read(stage)
        assert rec['check_domain_sha256']==sha(cert) and rec['status']=='PASS' and rec['eligible']==totals[r][1]
        assert len(rec['witnesses'])+len(rec['remaining_checks'])==rec['eligible']
        refs[str(stage.relative_to(ROOT))]=sha(stage)
        for h in rec['remaining_checks']:
            unit=(1<<34)-1
            assert len(h)==r and all(any((v>>j)&1 for v in h) for j in range(34))
            allowed=nullspace([x&y for x,y in combinations_with_replacement(h,2)],34)
            products=[x&y for x,y in combinations_with_replacement(allowed,2)]
            forms=[sum(((v&mask).bit_count()%2)<<j for j,v in enumerate(products)) for mask in [*h,unit]]
            coeff=coordinates(forms[-1],forms[:-1])
            assert coeff is not None
            residual=unit
            for i,check in enumerate(h):
                if coeff>>i&1:residual^=check
            assert all((v&residual).bit_count()%2==0 for v in products)
            # A full-support check combination over a field extension yields a
            # nondegenerate diagonal bilinear form on the 34 physical columns.
            # The entire physical row space is isotropic, so N <= 17 and q<=17-r.
            q_bound=min(len(allowed)-r,17-r)
            assert q_bound<=8
            additional.append(dict(check_rows=h,logical_ambient_basis=allowed,check_combination=coeff,q_bound=q_bound))
    mass=ROOT/'verification/alternating_mass/audit-through8.json';m=read(mass)
    assert m['status']=='PASS' and all(t['saturated'] for t in m['levels'])
    assert all(x['n']<34 and x['N']==x['w']==x['q']+1 for x in m['records'])
    for file in [mass,method,ROOT/'results/through27-certification.json']:
        refs[str(file.relative_to(ROOT))]=sha(file)
    report=dict(status='PASS',n=34,minimum_check_rank=10,exact_distance=2,maximum_possible_check_rank=11,
                check_classes_and_eligible=totals,all_eligible_covered=sum(v[1] for v in totals.values()),
                new_pareto_triples=0,additional_witnesses=additional,evidence=refs,source_sha256=sha(Path(__file__)))
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(totals,len(additional),report['all_eligible_covered'],flush=True)


if __name__=='__main__':main()
