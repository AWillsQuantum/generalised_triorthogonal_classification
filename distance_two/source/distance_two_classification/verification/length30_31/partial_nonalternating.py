"""Merge the audited nonalternating length-30 candidates and prove any unconditional minima."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys

D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'baseline'));from merge import add_frontier
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix


def read(path):return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def nonalternating(row):
    rows=row.get('logical_rows')
    if rows is None:rows=[int(v[::-1],2) for v in row['generator_matrix_rows'][:row['k']]]
    return any((a&b).bit_count()%2 for i,a in enumerate(rows) for b in rows[:i+1])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    evidence={}
    def bind(path):
        evidence[str(path.relative_to(D2))]=sha(path)
        return evidence[str(path.relative_to(D2))]
    prior=D2/'results/frontier-through29.json';cert=D2/'results/through29-certification.json'
    assert read(cert)['evidence']['results/frontier-through29.json']==bind(prior)
    assert read(cert)['complete_within_scope'] and read(cert)['maximum_input_length']==29;bind(cert)
    front={};earlier=set()
    for r in read(prior)['protocols']:
        if nonalternating(r):
            assert r['output_id'].startswith(('Q','GQ'))
            add_frontier(front,r);earlier.add(r['output_id'])
    close=D2/'results/n30-ranks3-through8-coverage.json'
    high=read(close);assert high['status']=='PASS' and high['complete_within_stated_scope'];bind(close)
    for p,h in high['evidence'].items():assert bind(D2/p)==h
    verify=D2/'verification/projective_nonunit'
    audited={}
    for p in ['bridge30-independent-audit.json','bridge30-r4-independent-audit-v2.json',
              'bridge30-engaging-independent-audit-v2.json','bridge30-pm-half-independent-audit-v2.json',
              'bridge30-rank2-k6-independent-audit.json']:
        path=verify/p;d=read(path);bind(path);assert d['passed']
        for idx, item in d['receipts'].items():
            assert idx not in audited
            audited[idx]=item['new_sha256'] if 'new_sha256' in item else item['sha256']
    previous=read(verify/'n30-high-original-audit.json')
    assert previous['status']=='PASS' and not previous['task_receipts'].keys()&audited.keys()
    audited.update(previous['task_receipts'])
    inventory={int(i):(D2/x['receipt'],x['sha256'],x['candidates']) for i,x in high['task_coverage'].items()
               if x['kind'] in ('explicit_tensor_and_optimal_width','original_canonicalization_and_optimal_width')}
    assert len(inventory)==7254
    k6=D2/'results/laptop/projective30-rank2-k6-resolved/publication-d5b4ec23c788598c.json'
    assert bind(k6)==read(verify/'bridge30-rank2-k6-independent-audit.json')['publication_sha256']
    for idx,v in read(k6)['receipts'].items():
        i=int(idx);assert i not in inventory
        path=k6.parent/f'bridge-task-{i:08}.json'
        inventory[i]=(path,v['sha256'],v['candidates'])
    assert set(map(int,audited))==set(inventory)
    candidates=Counter();seen=set()
    for i,(path,digest,count) in sorted(inventory.items()):
        assert sha(path)==digest==audited[str(i)]
        d=read(path);t=d['task']
        assert t['index']==i and t['n']==30 and t['r']>=2 and len(d['candidates'])==count
        for j,r in enumerate(d['candidates']):
            if not nonalternating(r):continue
            q,k=r['intrinsic_k'],r['k']
            assert r['n']==30 and r['r']==t['r'] and r['d_Z']==2 and r['N']==k+r['r'] and r['w']>=k+1
            assert r['output_id']==('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in r['output_words'])
            candidates[q]+=1;seen.add(r['output_id'])
            add_frontier(front,dict(r,source_task=i,source_ordinal=j))
    new_ids=seen-earlier
    rows=sorted((r for values in front.values() for r in values if r['n']==30),
                key=lambda r:(r['intrinsic_k'],r['output_id'],r['N'],r['w']))
    exact=0
    for r in rows:
        # A nonalternating tensor needs at least two checks; the last-input cut needs k+1 live rows.
        r['unconditional_pareto_triple']=r['N']==r['intrinsic_k']+2 and r['w']==r['intrinsic_k']+1
        r['exact_global_minimum_input_30']=r['output_id'] in new_ids
        exact+=r['unconditional_pareto_triple']
        verify_matrix(r)
    assert new_ids<={r['output_id'] for r in rows}
    result=dict(status='PASS',n=30,exact_distance=2,complete_length=False,source_sha256=sha(Path(__file__)),
                scope='Nonalternating survivors in the supplied length-30 task receipts, relative to the complete through-29 frontier.',
                tasks_with_output_receipts=len(inventory),earlier_classes=len(earlier),physical_nonalternating=sum(candidates.values()),
                physical_by_intrinsic=candidates,classes_of_exact_minimum_input_30=len(new_ids),
                provisional_n30_cost_triples=len(rows),unconditional_n30_pareto_triples=exact,
                proof='Every newly observed output lacks an earlier representative in the complete through-29 frontier. Any realization of a nonalternating output has r>=2 because a single full-support check is the all-ones vector. Its full and compressed costs therefore satisfy N>=q+2 and w>=k+1>=q+1. A surviving row attaining both bounds remains Pareto for all lengths.',
                evidence=evidence,protocols=rows)
    args.output.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
    print(len(inventory),sum(candidates.values()),len(new_ids),len(rows),exact,flush=True)


if __name__=='__main__':main()
