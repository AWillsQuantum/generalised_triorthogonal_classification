"""Independently replay rank-two seed injection, full shard union and witnesses."""
import argparse
import hashlib
import json
from itertools import combinations_with_replacement
from math import comb, factorial, prod
from pathlib import Path

D2=Path(__file__).resolve().parents[2]

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def read(path):return json.loads(path.read_bytes())
def stream(path):
    with path.open() as f:
        for line in f:yield json.loads(line)

def rank(rows):
    pivots={}
    for value in rows:
        while value:
            bit=value.bit_length()-1
            if bit in pivots:value^=pivots[bit]
            else:pivots[bit]=value;break
    return len(pivots)

def physical(n,H,L):
    assert all(type(r)is int and 0<=r<1<<n for r in H+L)
    assert rank(H+L)==len(H)+len(L)
    assert all((h&a&b).bit_count()%2==0 for h in H for a in H+L for b in H+L)
    assert all(r.bit_count()%2==0 for r in L)
    labels=[tuple(r>>j&1 for r in H+L)for j in range(n)]
    assert len(set(labels))==n
    B=rank([sum(((a&b).bit_count()%2)<<j for j,b in enumerate(L))for a in L])
    pairs=[a&b for a,b in combinations_with_replacement(L,2)]
    q=rank([sum(((r&p).bit_count()%2)<<j for j,p in enumerate(pairs))for r in L])
    return B,q

def body(r):return{k:r[k]for k in('key','logical_rows','automorphism_order','orbit_size')}

def audit(folder,domain_path,domain_pin,reference=None):
    assert sha(domain_path)==domain_pin
    domain=read(domain_path);assert domain['status']=='PASS'
    proofs=sorted(folder.glob('q??-proof.json'),reverse=True);assert proofs and proofs[0].name=='q13-proof.json'
    group=next(g for g in domain['groups']if g['check_space_id']==read(proofs[0])['inputs']['check_space_id'])
    H=group['check_rows'];sizes=group['fibres'];support=prod(factorial(m)for m in sizes)*prod(factorial(sizes.count(m))for m in set(sizes))
    parents=[];previous=None;results=[];last=14
    for path in proofs:
        p=read(path);inputs=p['inputs'];k=inputs['k'];assert k==last-1;last=k
        assert p['schema']=='d2-rank2-complete-nonalternating-descent-level-v1' and p['status']=='PASS'
        assert inputs['seed_domain_sha256']==domain_pin and inputs['n']==30 and inputs['r']==2 and inputs['check_rows']==H
        assert inputs['parent']==previous
        assert p['complete_nonalternating_projective_level'] and not p['full_isotropic_census']
        for name,digest in inputs['source_sha256'].items():assert sha(D2/name)==digest
        children={};ranges=[];cursor=visited=admissible=incidence=0
        def insert(r):
            r=body(r);key=tuple(r['key'])
            if key in children:assert children[key]['automorphism_order']==r['automorphism_order'] and children[key]['orbit_size']==r['orbit_size']
            else:children[key]=r
        for name,digest in sorted(p['shards'].items()):
            file=folder/name;assert sha(file)==digest;v=read(file);i=v['inputs'];f=v['footer']
            assert v['schema']=='d2-rank2-projective-down-shard-v1'
            assert i['worker_sha256']==inputs['native_sha256'] and i['worker_build_sha256']==inputs['native_build_sha256']
            assert i['n']==30 and i['check_rows']==H and i['parent_k']==k+1
            assert i['parent_ledger_sha256']==previous['ledger_sha256'] and i['parent_proof_sha256']==previous['proof_sha256']
            assert i['global_parent_start']==cursor and i['global_parent_count']==len(parents)
            end=i['global_parent_end'];assert cursor<end<=len(parents);batch=parents[cursor:end]
            data=''.join(' '.join(map(str,r['logical_rows']))+'\n'for r in batch).encode()
            assert hashlib.sha256(data).hexdigest()==i['input_sha256'] and i['input_count']==len(batch)
            assert f['kind']=='projective_complete' and f['support_order']==support
            assert f['input_orbits']==f['input_projective_orbits']==len(batch)
            assert f['input_projective_mass']==i['input_weight']==sum(r['orbit_size']for r in batch)
            expected_admissible=expected_incidence=0
            syndromes=[tuple(h>>j&1 for h in H)for j in range(30)]
            for parent in batch:
                L=parent['logical_rows'];columns=[sum((r>>j&1)<<a for a,r in enumerate(L))for j in range(30)]
                forbidden={columns[a]^columns[b]for a in range(30)for b in range(a+1,30)if syndromes[a]==syndromes[b]}
                assert 0 not in forbidden;count=(1<<(k+1))-1-len(forbidden)
                expected_admissible+=count;expected_incidence+=count*parent['orbit_size']
            assert f['admissible_functionals']==expected_admissible and f['weighted_incidence']==expected_incidence
            assert len(v['records'])==f['distinct_projective_orbits']==len({tuple(r['key'])for r in v['records']})
            assert all(r['kind']=='projective_orbit'for r in v['records'])
            for r in v['records']:insert(r)
            ranges.append([cursor,end]);cursor=end;visited+=f['visited_child_orbits'];admissible+=expected_admissible;incidence+=expected_incidence
        assert cursor==len(parents) and ranges==p['parent_ranges']
        assert (visited,admissible,incidence)==(p['visited_child_orbits'],p['admissible_functionals'],p['weighted_incidence'])
        seeds=[s for s in group['strata']if s['k']==k];assert inputs['seeds']=={s['proof']:s['proof_sha256']for s in seeds}
        seed_count=0
        for seed in sorted(seeds,key=lambda s:s['t']):
            file=D2/seed['proof'];assert sha(file)==seed['proof_sha256'];v=read(file)
            assert v['task']['check_rows']==H and v['task']['k']==k and v['support_order']==support
            assert len(v['orbits'])==seed['representatives'] and sum(r['orbit_size']for r in v['orbits'])==seed['labelled_mass']
            for r in v['orbits']:insert(r);seed_count+=1
        selected=[];raw=[];alternating=alternating_weight=0;hist={}
        for key,r in sorted(children.items()):
            assert len(r['logical_rows'])==k and r['automorphism_order']*r['orbit_size']==support
            B,q=physical(30,H,r['logical_rows']);assert B%2==0
            if not B:alternating+=1;alternating_weight+=r['orbit_size'];continue
            assert q>0;selected.append(r);hist[str(B)]=hist.get(str(B),0)+1
            raw.append(dict(kind='raw_candidate',n=30,k=k,r=2,check_rows=H,logical_rows=r['logical_rows'],intrinsic_k=q,d_Z=2,error_coefficient=sum(comb(m,2)for m in sizes),orbit_size=r['orbit_size']))
        assert len(children)==p['union_projective_orbits'] and seed_count==p['maximal_seed_injections']
        assert len(selected)==p['nonalternating_orbits'] and sum(r['orbit_size']for r in selected)==p['weighted_nonalternating']
        assert (alternating,alternating_weight,hist)==(p['alternating_orbits_discarded'],p['alternating_weight_discarded'],p['common_rank_histogram'])
        ledger=folder/f'q{k:02}-flags.jsonl';raw_path=folder/f'q{k:02}-raw.jsonl'
        assert sha(ledger)==p['ledger_sha256'] and sha(raw_path)==p['raw_sha256']
        assert list(stream(ledger))==selected and list(stream(raw_path))==raw
        exact_reference=False
        if reference is not None and (oldpath:=reference/f'q{k:02}-proof.json').exists():
            old=read(oldpath);assert old['complete_projective_level']
            assert old['projective_orbits']==selected
            assert old['raw_candidates']==raw;exact_reference=True
        results.append(dict(k=k,proof_sha256=sha(path),orbits=len(selected),weighted_orbits=p['weighted_nonalternating'],native_shards=len(ranges),original_reference_equal=exact_reference))
        parents=selected;previous=dict(ledger=ledger.name,ledger_sha256=sha(ledger),proof=path.name,proof_sha256=sha(path),count=len(selected))
    return dict(schema='d2-rank2-descent-union-independent-audit-v1',status='PASS',seed_domain_sha256=domain_pin,check_space_id=group['check_space_id'],levels=results,flags=sum(v['orbits']for v in results),source_sha256=sha(Path(__file__).resolve()),scope='Every parent range, native child-key union, injected maximal seed, exact incidence, physical witness, common-form filter, raw record and ledger hash replayed independently. Native group keys remain bound to the separately reviewed native worker.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('output',type=Path);p.add_argument('--domain',type=Path,default=D2/'data/rank2-maximal-seeds30.json');p.add_argument('--domain-sha256',required=True);p.add_argument('--reference',type=Path);a=p.parse_args()
    report=audit(a.folder,a.domain,a.domain_sha256,a.reference)
    assert not a.output.exists();a.output.write_text(json.dumps(report,indent=2)+'\n');print(report['flags'])

if __name__=='__main__':main()
