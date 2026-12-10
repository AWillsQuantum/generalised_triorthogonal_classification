"""Independent staged checks for exact arithmetic and physical radical rows."""
from collections import defaultdict
import hashlib
import json
from math import prod
import os
from pathlib import Path
import random
import subprocess
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'baseline'


def execute(binary,args,success=True):
    env=dict(os.environ,D2_PREFIX_THREADS='3')
    result=subprocess.run([str(binary),*map(str,args)],text=True,capture_output=True,env=env)
    assert (result.returncode==0)==success,(args,result.stderr)
    return [json.loads(line) for line in result.stdout.splitlines()] if success else result.stderr


def blocks(q):
    rows=[0]*q;column=0
    def gate(indices):
        nonlocal column
        for mask in range(1,1<<len(indices)):
            for j,i in enumerate(indices):
                if mask>>j&1:rows[i]|=1<<column
            column+=1
    for i in range(q//3):gate([3*i,3*i+1,3*i+2])
    if q%3==1:gate([q-1])
    if q%3==2:gate([q-2,q-1])
    return rows,column


def mix(rows):
    rng=random.Random(613);rows=rows[:]
    for _ in range(60*len(rows)):
        i,j=rng.sample(range(len(rows)),2);rows[i]^=rows[j]
    return rows


def main():
    start=time.monotonic()
    raw_worker=BASE/'raw-prefix-worker-q13';tensor_worker=BASE/'tensor-worker-q13';old=BASE/'worker-exact'
    unit=(1<<22)-1
    raw=execute(raw_worker,[22,6,unit]);groups=defaultdict(list)
    for record in raw:groups[record['k']].append(record)
    for q,records in groups.items():
        census=records[-1];candidates=records[:-1]
        assert census['kind']=='census'
        expected=prod(2**(20-i)-2**i for i in range(q))//prod(2**q-2**i for i in range(q))
        assert census['weighted_subspaces']==expected
        assert len(candidates)==census['nonzero_representatives']
        assert sum(c['orbit_size'] for c in candidates)==census['weighted_nonzero']
        assert all(c['kind']=='raw_candidate' and len(c['logical_rows'])==q for c in candidates)
    reconstructed=[]
    for record in groups[6][:-1]:
        classification=execute(tensor_worker,[6,*record['logical_rows']])[0]
        assert classification['intrinsic_k']==record['intrinsic_k']
        reconstructed.append(dict(record,**classification,kind='candidate'))
    reconstructed.append(groups[6][-1])
    expected=execute(old,[22,6,'orbits',unit])
    assert reconstructed==expected

    # Physical dimension13 must dispatch on intrinsic dimension11, preserving
    # the old four-word graph key after basis mixing with radical directions.
    rows,column=blocks(11)
    rows+= [3<<column,3<<(column+2)]
    rows=mix(rows)
    actual11=execute(tensor_worker,[13,*rows])[0]
    reference11=json.loads((ROOT/'verification/tensor-graph-q11.json').read_text())
    assert actual11==dict(intrinsic_k=11,canonicalization='pairing-product-graph-v1',output_words=reference11['key'])

    rows,column=blocks(3)
    rows += [3<<(column+2*i) for i in range(10)]
    actual3=execute(tensor_worker,[13,*mix(rows)])[0]
    baseline_ccz=next(c for c in execute(old,[8,3,'orbits',255]) if c['kind']=='candidate')
    assert actual3=={k:baseline_ccz[k] for k in ('intrinsic_k','canonicalization','output_words')}

    zero_error=execute(tensor_worker,[13,*[3<<(2*i) for i in range(13)]],False)
    assert 'Clifford-trivial' in zero_error
    dependence_error=execute(tensor_worker,[3,1,2,3],False)
    assert 'Dependent logical rows' in dependence_error
    record=dict(status='PASS',analytic_censuses=6,
                monolithic_candidate_records_compared=len(reconstructed)-1,
                physical13_intrinsic11=actual11,physical13_intrinsic3=actual3,
                rejects_zero_tensor=True,rejects_dependent_logical_rows=True,
                elapsed_seconds=time.monotonic()-start,
                binaries_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (raw_worker,tensor_worker,old)},
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (HERE/'native-semantics.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record))


if __name__=='__main__':main()
