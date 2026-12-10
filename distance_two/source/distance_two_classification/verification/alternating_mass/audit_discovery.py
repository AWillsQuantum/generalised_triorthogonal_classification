"""Turn bounded q9 searches into exact legacy-ID witnesses and orbit masses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from math import comb,prod
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'intrinsic_normalization'))
from independent_audit import terms,sha,image,intrinsic,tensor,rank
from independent_physical import physical_words
from schreier import order
sys.path.insert(0,str(D2.parent/'research/verification'))
from width import schedule
spec=importlib.util.spec_from_file_location('discovery_physical_replay',D2/'baseline/projective_processing/verify.py');REPLAY=importlib.util.module_from_spec(spec);spec.loader.exec_module(REPLAY)
ENV=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')

def combine(rows,coefficients):
    value=0
    for i,row in enumerate(rows):
        if coefficients>>i&1:value^=row
    return value

def main():
    p=argparse.ArgumentParser();p.add_argument('ledgers',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();assert not a.output.exists()
    begun=time.monotonic();base=json.loads((HERE/'audit-through9.json').read_bytes());oldkeys={tuple(r['group']['words']) for r in base['records'] if r['q']==9}
    registry=json.loads((HERE.parent/'intrinsic_normalization/through27-translation.json').read_bytes())['classes']
    oldnormalized={tuple(registry[r['output_id']]['words']) for r in base['records'] if r['q']==9}
    parentpath=D2/'verification/selfdual-seeds/n28/q13-raw.jsonl';parents=[json.loads(s) for s in parentpath.open()][:-1]
    found={};summaries=[]
    for ledger in a.ledgers:
        lines=[json.loads(s) for s in ledger.open()];assert lines[-1]['kind']=='discovery_summary';summaries.append(lines.pop())
        for row in lines:
            assert row['kind']=='discovered' and row['n']==28 and row['k']==9
            key=tuple(row['words']);assert key not in oldnormalized
            found.setdefault(key,row)
    records=list(found.values());payload=''.join('9 '+' '.join(map(str,r['input_words']))+'\n' for r in records)
    answer=subprocess.run([str(HERE/'groups')],input=payload,text=True,capture_output=True,check=True,timeout=600,env=ENV)
    groups=[json.loads(s) for s in answer.stdout.splitlines()];assert len(groups)==len(records)
    worker=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    def canonical(row):
        result=subprocess.run([str(worker),'--witness','9',*map(str,row['logical_rows'])],text=True,capture_output=True,check=True,timeout=120,env=ENV)
        return json.loads(result.stdout)
    with ThreadPoolExecutor(max_workers=2) as pool:legacy=list(pool.map(canonical,records))
    identities=set();mass=0;verified=[];gl9=prod(512-(1<<i) for i in range(9));unit=(1<<28)-1
    for row,group,canonical in zip(records,groups,legacy,strict=True):
        parent=parents[row['parent_index']];physical=row['logical_rows'];coordinates=row['coordinates_in_parent']
        assert len(physical)==len(coordinates)==9 and rank(coordinates)==9 and all(0<x<1<<13 for x in coordinates)
        assert physical==[combine(parent['logical_rows'],x) for x in coordinates]
        assert rank(physical+[unit])==10 and all(0<x<1<<28 and x.bit_count()%2==0 for x in physical)
        assert all((x&y).bit_count()%2==0 for x in physical for y in physical)
        columns=[sum(((x>>j)&1)<<i for i,x in enumerate(physical)) for j in range(28)]
        assert len(set(columns))==28
        words=physical_words(physical);assert words==row['input_words'] and intrinsic(tensor(9,words))==9
        assert image(9,words,row['basis'])==row['words']
        assert image(9,words,group['basis'])==group['words'] and tuple(group['words']) not in oldkeys
        oldkeys.add(tuple(group['words']))
        for generator in group['generators']:assert image(9,words,generator)==words
        independent_order=order(group['generators'],9);assert independent_order['order']==group['group_order']
        assert gl9%group['group_order']==0;orbit=gl9//group['group_order'];mass+=orbit
        assert canonical['intrinsic_k']==9 and canonical['canonicalization']=='pairing-product-graph-v1'
        assert image(9,words,canonical['witness']['basis_in_logical_rows'])==canonical['output_words']
        name='GQ9_'+''.join(f'{w:016x}' for w in canonical['output_words']);assert name not in identities and name not in registry;identities.add(name)
        matrix=[format(x,'028b')[::-1] for x in physical+[unit]]
        protocol=dict(n=28,k=9,r=1,intrinsic_k=9,d_Z=2,error_coefficient=comb(28,2),logical_rows=physical,check_rows=[unit],
            N=10,w=10,generator_matrix_rows=matrix,schedule=schedule(matrix,9,list(range(1,29))),
            output_id=name,output_words=canonical['output_words'],canonicalization=canonical['canonicalization'])
        REPLAY.replay_schedule(protocol,protocol)
        verified.append(dict(protocol=protocol,discovery=row,legacy_witness=canonical,faithful_graph=group,
            independent_group_order=independent_order,orbit_mass=orbit))
    previous=base['levels'][-1];represented=previous['represented_forms']+mass;residual=previous['total_forms']-represented;assert residual>=0
    source_paths=[Path(__file__),HERE/'discover9.cpp',HERE/'discover9.build.json',HERE/'audit-through9.json',HERE/'groups.cpp',HERE/'build.json',HERE/'schreier.py',
        HERE.parent/'intrinsic_normalization/normalize.cpp',HERE.parent/'intrinsic_normalization/independent_audit.py',HERE.parent/'intrinsic_normalization/independent_physical.py',
        HERE.parent/'intrinsic_normalization/through27-translation.json',D2/'baseline/projective_processing/verify.py',parentpath,worker,worker.with_suffix('.build.json'),*a.ledgers]
    result=dict(schema='d2-alternating-witness-mass-extension-v1',status='PASS',n=28,k=9,old_intrinsic9_classes=280,new_intrinsic9_classes=len(verified),
        total_forms=previous['total_forms'],represented_forms=represented,residual_forms=residual,saturated=residual==0,
        new_orbit_mass=mass,records=verified,discovery_summaries=summaries,sources={str(x.resolve().relative_to(D2)):sha(x) for x in source_paths},
        elapsed_seconds=time.monotonic()-begun,scope='Physical distance-two witnesses and exact output orbit masses only; no physical logical-task census is asserted. Existing output IDs are unchanged.')
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ('records','sources','discovery_summaries')}))

if __name__=='__main__':main()
