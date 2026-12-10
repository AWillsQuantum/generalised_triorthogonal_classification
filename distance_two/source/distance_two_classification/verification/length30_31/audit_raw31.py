"""Independent mathematical validation of fetched n31 raw levels and proof overlap."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations_with_replacement
import json
from math import comb
from pathlib import Path
import time

D2=Path(__file__).resolve().parents[2]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(rows):
    pivots={}
    for word in rows:
        while word:
            p=(word&-word).bit_length()-1
            if p not in pivots:pivots[p]=word;break
            word^=pivots[p]
    return len(pivots)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('campaign',type=Path);p.add_argument('output',type=Path);p.add_argument('--raw-build',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Use a new audit evidence filename')
    started=time.monotonic();domain_path=D2/'data/tasks31.json';selection_path=D2/'analysis/logical-survivors31.json';proof_path=D2/'analysis/logical-pruning31.json'
    domain=json.loads(domain_path.read_text());selection=json.loads(selection_path.read_text());proof=json.loads(proof_path.read_text());worker=json.loads(a.raw_build.read_text())['binary_sha256'];dh=sha(domain_path)
    assert selection['manifest_sha256']==dh==proof['manifest']['sha256'] and selection['exclusion_certificate_sha256']==sha(proof_path)
    tasks={(t['check_space_id'],t['k']):t for t in domain['tasks']}
    groups={}
    for i in selection['task_indices']:
        t=domain['tasks'][i];groups[t['check_space_id']]=max(groups.get(t['check_space_id'],0),t['k'])
    expected={(h,k) for h,maximum in groups.items() for k in range(1,maximum+1)}
    excluded={x['task_index']:x['claim'] for x in proof['excluded_tasks']}
    seen=set();candidates=0;overlaps=0;degenerate=0;inventory=[]
    for receipt_path in sorted((a.campaign/'raw-cache').glob('*/*.receipt.json')):
        receipt=json.loads(receipt_path.read_text());source=receipt['inputs'];key=source['check_space_id'],source['k'];task=tasks[key]
        assert key in expected and key not in seen;seen.add(key)
        assert receipt['schema']=='d2-staged-raw-level-receipt-v1' and source['domain_sha256']==dh and source['worker_sha256']==worker
        assert all(source[k]==task[k] for k in ['n','r','k','check_rows'])
        raw_path=receipt_path.with_name(receipt_path.name.replace('.receipt.json','.jsonl'))
        assert sha(raw_path)==receipt['stdout_sha256']
        records=[json.loads(line) for line in raw_path.read_text().splitlines()];census=records.pop()
        assert census==receipt['census'] and census['mode']=='orbits' and census['kind']=='census'
        assert all(census[k]==task[k] for k in ['n','r','k'])
        assert len(records)==census['nonzero_representatives'] and sum(x['orbit_size'] for x in records)==census['weighted_nonzero']
        assert 0<=census['weighted_nonzero']<=census['weighted_projective']<=census['weighted_subspaces']
        assert 0<=census['nonzero_representatives']<=census['projective_representatives']<=census['representatives']
        if task['index'] in excluded:
            claim=excluded[task['index']];overlaps+=1
            assert census['weighted_subspaces' if claim=='no_isotropic_subspace' else 'weighted_projective']==0
        for raw in records:
            assert raw['kind']=='raw_candidate' and raw['d_Z']==2 and raw['orbit_size']>0
            n,k,r=(raw[x] for x in ['n','k','r']);rows=raw['logical_rows']+raw['check_rows']
            assert n==31 and len(rows)==k+r<=15 and rank(rows)==k+r
            assert raw['check_rows']==task['check_rows'] and all(0<=row<1<<n for row in rows)
            columns=[sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)]
            assert len(set(columns))==n
            syndromes=Counter(c>>k for c in columns);assert 0 not in syndromes
            coefficient=sum(comb(v,2) for v in syndromes.values());assert coefficient>0 and raw['error_coefficient']==coefficient
            for check in raw['check_rows']:
                assert all((check&x&y).bit_count()%2==0 for x,y in combinations_with_replacement(rows,2))
            pairs=list(combinations_with_replacement(raw['logical_rows'],2))
            slices=[sum(((row&x&y).bit_count()%2)<<i for i,(x,y) in enumerate(pairs)) for row in raw['logical_rows']]
            assert rank(slices)==raw['intrinsic_k']>0
            degenerate+=raw['intrinsic_k']<k;candidates+=1
        inventory.append(dict(path=str(receipt_path),sha256=sha(receipt_path),raw_sha256=receipt['stdout_sha256']))
    result=dict(status='PASS',scope='Fetched raw levels and physical witnesses; tensor/width task processing is separate',
                expected_full_prefix_levels=len(expected),verified_levels=len(seen),complete_raw_prefix=seen==expected,
                missing_levels=sorted(expected-seen),physical_candidates=candidates,degenerate_output_candidates_retained=degenerate,
                proved_excluded_prefix_levels_cross_checked=overlaps,receipt_inventory=inventory,
                domain_sha256=dh,selection_sha256=sha(selection_path),proof_sha256=sha(proof_path),raw_build_sha256=sha(a.raw_build),
                auditor_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-started)
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['receipt_inventory','missing_levels']}))


if __name__=='__main__':main()
