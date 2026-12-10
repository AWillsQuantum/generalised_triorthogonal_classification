"""Test singleton-check-syndrome shortening on every isolated odd-length frontier row."""
import argparse
from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix,sha
sys.path.insert(0,str(D2.parent/'research/verification'));from width import rank,schedule
SOURCES={29:'results/interval29-layers-n29-8606f6bfae19abac.json',31:'results/frontier-interval31.json',33:'results/frontier33-projective/frontier.json'}
CERTS={29:'analysis/n29-native-pilot/engaging-completion.json',31:'verification/length30_31/interval31-audit.json',33:'verification/projective_nonunit/isolated33-all-orbits.json'}


def read(p):return json.loads(p.read_bytes())


def terms(rows):
    return tuple((a&b&c).bit_count()%2 for a,b,c in combinations_with_replacement(rows,3))


def columns(rows,n):
    return [sum(((v>>j)&1)<<i for i,v in enumerate(rows)) for j in range(n)]


def experiment(r):
    n,k,checks=(r[x] for x in ('n','k','r'))
    original=[int(s[::-1],2) for s in r['generator_matrix_rows']]
    old_tensor=terms(original[:k]);syndromes=columns(original[k:],n);counts=Counter(syndromes)
    assert 0 not in counts and n%2==1
    singleton=[j for j,s in enumerate(syndromes) if counts[s]==1]
    assert singleton or n>=45
    for j in singleton:
        h=next(i for i in range(k,k+checks) if original[i]>>j&1)
        modified=[v^original[h] if v>>j&1 else v for i,v in enumerate(original) if i!=h]
        after=columns(modified,n);c=Counter(after)
        assert after[j]==0 and c[0]==1 and all(m<=2 for m in c.values())
        keep=[i for i,v in enumerate(after) if i!=j and c[v]==1]
        rows=[sum(((v>>s)&1)<<a for a,s in enumerate(keep)) for v in modified]
        if rank(rows)!=len(rows):continue
        synd2=Counter(v>>k for v in (after[i] for i in keep))
        if 0 in synd2 or max(synd2.values(),default=0)<2:continue
        assert terms(rows[:k])==old_tensor
        assert all((a&b&h).bit_count()%2==0 for h in rows[k:] for a,b in combinations_with_replacement(rows,2))
        new_n=len(keep);strings=[format(v,f'0{new_n}b')[::-1] for v in rows]
        newpos={v+1:i+1 for i,v in enumerate(keep)}
        order=[newpos[v] for v in r['schedule']['order_1based'] if v in newpos]
        timing=schedule(strings,k,order);assert timing['width']<=r['w']
        row=dict(n=new_n,k=k,r=checks-1,intrinsic_k=r['intrinsic_k'],d_Z=2,error_coefficient=sum(m*(m-1)//2 for m in synd2.values()),
                 logical_rows=rows[:k],check_rows=rows[k:],N=len(rows),w=timing['width'],schedule=timing,
                 generator_matrix_rows=strings,canonicalization=r['canonicalization'],output_id=r['output_id'],output_words=r['output_words'])
        verify_matrix(row)
        return dict(singleton_column_1based=j+1,dropped_check_index_1based=h-k+1,kept_positions_1based=[s+1 for s in keep],
                    earlier_protocol=row,original_cost=[n,r['N'],r['w']])
    return None


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('n',type=int,choices=tuple(SOURCES))
    p.add_argument('output',type=Path);a=p.parse_args()
    assert __debug__ and not a.output.exists()
    source=D2/SOURCES[a.n];cert=D2/CERTS[a.n];d=read(source);c=read(cert)
    if a.n==29:assert c['complete'] and c['evidence'][SOURCES[a.n]]==sha(source)
    if a.n==31:assert c['status']=='PASS' and c['frontier_sha256']==sha(source)
    if a.n==33:assert c['status']=='PASS' and sha(source) in str(c)
    rows=d['protocols'];out={};missing=[];lengths=Counter()
    for i,r in enumerate(rows):
        assert r['n']==a.n and r['d_Z']==2
        got=experiment(r)
        if got:
            out[i]=got;lengths[got['earlier_protocol']['n']]+=1
        else:missing.append(i)
    result=dict(schema='d2-constructive-odd-frontier-shortening-v1',status='PASS',length=a.n,isolated_frontier_rows=len(rows),
                strictly_dominated_rows=len(out),all_strictly_dominated=not missing,unresolved_frontier_indices=missing,
                shorter_lengths=lengths,witnesses=out,frontier_sha256=sha(source),frontier_audit_sha256=sha(cert),
                code_sha256=sha(Path(__file__)),physical_verifier_sha256=sha(D2/'verification/audit_cutoff.py'),schedule_sha256=sha(D2.parent/'research/verification/width.py'))
    a.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(a.n,len(rows),len(out),len(missing),lengths,flush=True)


if __name__=='__main__':main()
