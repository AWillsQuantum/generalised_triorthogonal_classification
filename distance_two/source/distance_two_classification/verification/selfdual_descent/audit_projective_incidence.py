"""Exhaustive small hyperplane projectivity and exact weighted-incidence check."""
import json
from math import factorial
import time

from audit_actual import D2,HERE,full_keys,physical,read,sha
from audit_down_small import combine
from audit import rank


def main():
    started=time.monotonic();catalogues=read(D2/'results/saturated-n28/small-catalogues.json')['classes'];reports=[]
    for n in (8,10,12,14,16):
        h=(1<<n)-1;upper=n//2-1;child_dimension=upper-1;parents=[]
        for full in catalogues[str(n)]:
            basis=[h];logical=[]
            for row in full:
                if rank(basis+[row])>len(basis):basis.append(row);logical.append(row)
            parents.append(logical)
        parent_keys=full_keys([(n,[h],l)for l in parents],HERE/f'projective-parent-keys-n{n}.json')
        children=[];incidence=0;count=0;tested=0;nonprojective_parent_children=0
        for logical,parent_key in zip(parents,parent_keys,strict=True):
            columns=[sum(((row>>j)&1)<<i for i,row in enumerate(logical)) for j in range(n)]
            parent_projective=len(set(columns))==n
            forbidden={a^b for i,a in enumerate(columns) for b in columns[i+1:]}
            allowed=0
            for f in range(1,1<<upper):
                p=(f&-f).bit_length()-1
                coefficient_basis=[(1<<i)|(((f>>i)&1)<<p) for i in range(upper) if i!=p]
                child=[combine(v,logical) for v in coefficient_basis]
                is_projective=physical(n,[h],child)[0];tested+=1
                if parent_projective:assert is_projective==(f not in forbidden)
                else:
                    assert not is_projective;nonprojective_parent_children+=1
                if is_projective:allowed+=1;children.append((n,[h],child))
            if parent_projective:
                assert allowed==(1<<upper)-1-len(forbidden)
                incidence+=allowed*(factorial(n)//parent_key['automorphism_group_order']);count+=1
        child_keys=full_keys(children,HERE/f'projective-child-keys-n{n}.json')
        distinct={tuple(v['key_words']):v['automorphism_group_order'] for v in child_keys}
        mass=sum(factorial(n)//order for order in distinct.values())
        extensions=(1<<(n-2-2*child_dimension))-1
        assert incidence==mass*extensions
        reports.append(dict(n=n,upper_logical_dimension=upper,child_logical_dimension=child_dimension,
            projective_parent_orbits=count,tested_hyperplanes=tested,nonprojective_parent_children_rejected=nonprojective_parent_children,
            projective_child_orbits=len(distinct),projective_child_mass=mass,upper_extensions_per_child=extensions,
            weighted_parent_incidence=incidence))
    result=dict(status='PASS',source_sha256=sha(HERE/'audit_projective_incidence.py'),cases=reports,elapsed_seconds=time.monotonic()-started)
    out=HERE/'projective-incidence-audit.json';assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
