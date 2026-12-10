"""Exact orbit-mass saturation using independently encoded faithful graphs."""
import argparse
from collections import Counter
import json
from math import comb,prod
import os
from pathlib import Path
import random
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import terms,tensor,intrinsic,image,changed,sha

def gl(q):return prod((1<<q)-(1<<i) for i in range(q))
def gaussian(n,q):
    numerator=prod((1<<n)-(1<<i) for i in range(q));denominator=gl(q)
    assert numerator%denominator==0;return numerator//denominator

def main():
    p=argparse.ArgumentParser();p.add_argument('--maximum',type=int,choices=(8,9),default=8);a=p.parse_args()
    begun=time.monotonic();frontier=D2/'results/frontier-through27.json';document=json.loads(frontier.read_bytes())
    certificate=D2/'results/through27-certification.json'
    selected={}
    for row in document['protocols']:
        q=row['intrinsic_k'];words=row['output_words']
        if q>a.maximum or row['N']!=q+1 or row['w']!=q+1:continue
        if any(len(set(t))<3 and words[j//64]>>(j%64)&1 for j,t in enumerate(terms(q))):continue
        assert q==row['k'] and row['r']==1 and row['d_Z']==2 and row['n']<=27
        assert row['generator_matrix_rows'][-1]=='1'*row['n']
        assert intrinsic(tensor(q,words))==q
        selected.setdefault(row['output_id'],row)
    rows=[selected[name] for name in sorted(selected)]
    inputs=[(r['intrinsic_k'],r['output_words']) for r in rows]
    rng=random.Random(2026120981)
    # One changed basis per dimension tests canonicality and order invariance.
    probes=[]
    for q in sorted({r['intrinsic_k'] for r in rows}):
        i=next(i for i,r in enumerate(rows) if r['intrinsic_k']==q)
        probes.append(i);inputs.append((q,image(q,rows[i]['output_words'],changed(q,rng))))
    payload=''.join(' '.join(map(str,[q,*words]))+'\n' for q,words in inputs)
    env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
    result=subprocess.run([str(HERE/'groups')],input=payload,capture_output=True,text=True,check=True,timeout=3600,env=env)
    answers=[json.loads(line) for line in result.stdout.splitlines()];assert len(answers)==len(inputs)
    for (q,words),answer in zip(inputs,answers,strict=True):
        assert answer['q']==q and image(q,words,answer['basis'])==answer['words']
        for generator in answer['generators']:assert image(q,words,generator)==words
    for i,answer in zip(probes,answers[len(rows):],strict=True):
        assert answer['words']==answers[i]['words'] and answer['group_order']==answers[i]['group_order']
    keys=set();nondegenerate=Counter();records=[]
    for row,answer in zip(rows,answers[:len(rows)],strict=True):
        q=row['intrinsic_k'];key=(q,tuple(answer['words']));assert key not in keys;keys.add(key)
        order=answer['group_order'];assert order>0 and gl(q)%order==0
        mass=gl(q)//order;nondegenerate[q]+=mass
        records.append(dict(output_id=row['output_id'],q=q,n=row['n'],N=row['N'],w=row['w'],input_words=row['output_words'],
            group=answer,orbit_mass=mass))
    levels=[]
    for k in range(a.maximum+1):
        contributions={str(q):gaussian(k,q)*nondegenerate[q] for q in range(k+1) if nondegenerate[q]}
        # The unique zero form has radical dimension k.
        represented=1+sum(contributions.values());total=1<<comb(k,3)
        assert represented<=total
        levels.append(dict(k=k,total_forms=total,represented_forms=represented,residual_forms=total-represented,
            saturated=represented==total,nonzero_contributions_by_intrinsic_dimension=contributions))
    artifact=dict(schema='d2-alternating-form-mass-audit-v1',status='PASS',maximum_dimension=a.maximum,
        sources={str(path.relative_to(D2)):sha(path) for path in [Path(__file__),HERE/'groups.cpp',HERE/'groups',HERE/'build.json',
            D2/'verification/intrinsic_normalization/independent_audit.py',frontier,certificate]},
        classes_by_dimension=dict(Counter(r['intrinsic_k'] for r in rows)),nondegenerate_form_masses=dict(nondegenerate),
        records=records,levels=levels,changed_basis_checks=len(probes),all_generators_replayed=True,elapsed_seconds=time.monotonic()-begun,
        scope='Exact alternating-form universe on k<=maximum_dimension; protocol dominance requires the certified witnesses and future input n>=28. This is not an ordinary logical-task receipt.')
    destination=HERE/f'audit-through{a.maximum}.json';assert not destination.exists();destination.write_text(json.dumps(artifact,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',classes=len(rows),levels=levels,elapsed_seconds=artifact['elapsed_seconds'])))

if __name__=='__main__':main()
