"""Replay every equivalence, anchor and physical schedule for a completed unit-check task."""
import argparse
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys

from audit import sha, verify, rank

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT.parent/'research/verification'))
from width import schedule


def load(path):return json.loads(path.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('task','domain','raw','proof','anchors','build','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args()
    if not __debug__ or a.output.exists():raise RuntimeError('Verification requires enabled assertions and a fresh output')
    task=load(a.task); grouped=load(a.proof); domain=load(a.domain)
    raw_receipt=load(a.raw.with_suffix('.receipt.json'));rows=[json.loads(line) for line in a.raw.read_text().splitlines()];census=rows.pop()
    spec=task['inputs']['task'];n=spec['n'];k=spec['k'];unit=(1<<n)-1
    assert spec==domain['tasks'][spec['index']] and spec['check_rows']==[unit] and spec['r']==1
    assert task['schema']=='d2-logical-task-result-v1' and task['inputs']['domain_sha256']==raw_receipt['inputs']['domain_sha256']==sha(a.domain)
    assert raw_receipt['inputs']==grouped['inputs'] and all(grouped['inputs'][key]==spec[key] for key in ('n','r','k','check_space_id','check_rows'))
    assert grouped['level_sha256']==task['worker_stdout_sha256']==raw_receipt['stdout_sha256']==sha(a.raw)
    assert grouped['receipt_sha256']==task['grouping_evidence']['raw_receipt_sha256']==sha(a.raw.with_suffix('.receipt.json'))
    assert sha(a.proof)==task['grouping_evidence']['grouping_sha256']
    assert task['census']==raw_receipt['census']==census and task['inputs']['worker_sha256']==grouped['inputs']['worker_sha256']
    assert sum(c['orbit_size'] for c in rows)==census['weighted_nonzero'] and len(rows)==census['nonzero_representatives']==grouped['records']
    sha_proof=sha(a.proof);anchors={entry['index']:entry for entry in grouped['anchors']};evidence=task['grouping_evidence']['anchor_sha256s'];build=load(a.build)
    assert set(map(int,evidence))==set(anchors) and len(anchors)==len(grouped['anchors'])
    canonical={}
    for index,entry in anchors.items():
        path=a.anchors/f'anchor-{index:06d}.json';assert sha(path)==evidence[str(index)]
        record=load(path);identity=record['inputs'];tensor=record['result']
        assert identity['tensor_worker_sha256']==build['binary_sha256'] and identity['tensor_build_sha256']==sha(a.build)
        assert identity['groups_sha256']==sha_proof and identity['level_sha256']==grouped['level_sha256']
        assert identity['index']==index and identity['logical_rows']==rows[index]['logical_rows']
        assert tensor['intrinsic_k']==entry['intrinsic_k'] and grouped['anchor_and_basis_in_physical_logicals'][index][0]==index
        canonical[index]=tensor
    for idx,(raw,candidate,(anchor,basis)) in enumerate(zip(rows,task['candidates'],grouped['anchor_and_basis_in_physical_logicals'],strict=True)):
        assert 0<=anchor<=idx and anchor in anchors
        assert all(candidate[key]==value for key,value in raw.items() if key!='kind') and candidate['kind']=='candidate'
        assert raw['k']==k and raw['n']==n and raw['r']==1 and raw['check_rows']==[unit]
        desc=anchors[anchor];verify(raw['logical_rows'],dict(q=desc['intrinsic_k'],grouped=True,key=desc['words'],basis_in_logical_rows=basis))
        tensor=canonical[anchor];assert all(candidate[key]==value for key,value in tensor.items())
        q=candidate['intrinsic_k'];words=candidate['output_words'];scheme='lexicographic' if q<=6 else 'pairing-product-graph-v1' if q<=11 else 'line-product-graph-v2'
        assert candidate['canonicalization']==scheme and candidate['output_id']==('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{v:016x}' for v in words)
        physical=raw['logical_rows']+[unit];assert rank(physical)==k+1 and all(0 < v <= unit for v in physical)
        assert all((u&v).bit_count()%2==0 for u,v in combinations_with_replacement(physical,2))
        assert len({tuple(v>>j&1 for v in physical) for j in range(n)})==n
        assert candidate['d_Z']==2 and candidate['error_coefficient']==n*(n-1)//2
        strings=[format(v,f'0{n}b')[::-1] for v in physical];assert candidate['generator_matrix_rows']==strings
        actual=schedule(strings,k,candidate['schedule']['order_1based']);assert actual==candidate['schedule']
        assert actual['width']==candidate['w']==candidate['N']==k+1
    result=dict(passed=True,candidates=len(rows),anchors=len(anchors),task_index=spec['index'],n=n,k=k,
                width_proof='Every order has full prefix rank N and remaining check rank one on its last T input. The literal schedules attain N.',
                evidence={str(path):sha(path) for path in (a.task,a.domain,a.raw,a.proof,a.build,Path(__file__),Path(__file__).with_name('audit.py'))})
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(len(rows),'equivalences, physical matrices and optimal schedules independently verified')

if __name__=='__main__':main()
