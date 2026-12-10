"""Independent unit weight-two pruning proof checks and stored-ledger audit."""
from collections import defaultdict
import hashlib
from itertools import combinations
import json
from math import prod
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXPERIMENT=ROOT/'baseline/projective_prefix'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def basis(rows):
    pivots={}
    for x in rows:
        for p in sorted(pivots):
            if x>>p&1:x^=pivots[p]
        if not x:continue
        bit=(x&-x).bit_length()-1
        for p in pivots:
            if pivots[p]>>bit&1:pivots[p]^=x
        pivots[bit]=x
    return tuple(pivots[p] for p in sorted(pivots))


def reduce(x,rows):
    for row in rows:
        if x&(row&-row):x^=row
    return x


def has_pair(rows,n):
    return any(reduce((1<<i)^(1<<j),rows)==0 for i,j in combinations(range(n),2))


def symplectic(m,q):
    return prod(2**(2*m-i)-2**i for i in range(q))//prod(2**q-2**i for i in range(q))


def main():
    manifest=EXPERIMENT/'experiment-manifest.json'
    frozen=json.loads(manifest.read_text())
    for name,h in frozen['files'].items():assert sha(EXPERIMENT/name)==h
    # Exhaust all actual n8 subspaces containing the unit, without native code.
    n=8;unit=255;levels=[{(unit,)}];transitions=0;good_transitions=0
    for q in range(3):
        following=set()
        for rows in levels[-1]:
            good=not has_pair(rows,n)
            forbidden=set()
            if good:
                for i,j in combinations(range(n),2):
                    if any(((row>>i)^(row>>j))&1 for row in rows):continue
                    residue=reduce((1<<i)^(1<<j),rows)
                    assert residue
                    forbidden.add(residue)
            for v in range(1,1<<n):
                if v.bit_count()%2 or any((v&row).bit_count()%2 for row in rows) or not reduce(v,rows):continue
                child=basis((*rows,v));following.add(child);transitions+=1
                child_bad=has_pair(child,n)
                if not child_bad:assert good
                if good:
                    assert (reduce(v,rows) in forbidden)==child_bad
                    good_transitions+=1
        levels.append(following)
        assert len(following)==symplectic(3,q+1)
    regression=json.loads((EXPERIMENT/'regression-through24.json').read_text())
    comparisons=[];total_candidates=0
    for case in regression['cases']:
        n=case['n'];m=n//2-1
        old=Path(case['full_run']['reused_complete_reference']) if 'reused_complete_reference' in case['full_run'] else EXPERIMENT/f'n{n}-full.jsonl'
        new=EXPERIMENT/f'n{n}-pruned.jsonl'
        assert sha(old)==case['full_file_sha256'] and sha(new)==case['pruned_file_sha256']
        full=[json.loads(line) for line in old.read_text().splitlines()]
        restricted=[json.loads(line) for line in new.read_text().splitlines()]
        a=defaultdict(list);b=defaultdict(list)
        for record in full:a[record['k']].append(record)
        for record in restricted:b[record['k']].append(record)
        assert set(a)==set(b)==set(range(1,m+1))
        for q in a:
            assert a[q][:-1]==b[q][:-1]
            census=b[q][-1];old_census=a[q][-1]
            assert census['kind']=='projective_census' and census['schema']=='d2-projective-feasible-census-v1'
            assert census['mode']=='projective-orbits' and census['projective_domain_complete']
            assert census['full_isotropic_orbit_count'] is None
            assert 'weighted_subspaces' not in census and 'representatives' not in census
            expected=symplectic(m,q)
            assert census['analytic_full_weighted_isotropic_subspaces']==old_census['weighted_subspaces']==expected
            for field in ('projective_representatives','weighted_projective','nonzero_representatives','weighted_nonzero'):
                assert census[field]==old_census[field]
            assert census['weighted_projective']<=census['weighted_retained_subspaces']<=expected
            assert census['projective_representatives']<=census['retained_representatives']<=old_census['representatives']
            candidates=b[q][:-1]
            assert len(candidates)==census['nonzero_representatives']
            assert sum(c['orbit_size'] for c in candidates)==census['weighted_nonzero']
            for c in candidates:
                assert c['check_rows']==[(1<<n)-1] and c['error_coefficient']==n*(n-1)//2
                rows=basis(c['check_rows']+c['logical_rows'])
                assert len(rows)==q+1 and not has_pair(rows,n)
                columns=[sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)]
                assert len(set(columns))==n
            total_candidates+=len(candidates)
        comparisons.append(dict(n=n,levels=len(a),candidate_orbits=sum(len(x)-1 for x in b.values())))
    report=dict(schema='d2-independent-projective-prefix-audit-v1',status='PASS',
                source_sha256=sha(Path(__file__)),experiment_manifest_sha256=sha(manifest),
                exhaustive_n8_subspace_counts=[len(x) for x in levels],
                exhaustive_n8_isotropic_transitions=transitions,
                exhaustive_n8_forbidden_coset_comparisons=good_transitions,
                ledger_comparisons=comparisons,complete_projective_candidate_orbits=total_candidates,
                full_isotropic_orbit_census_claimed=False,production_adapter_compatible=False,
                unresolved_mathematical_issues=[])
    (HERE/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
