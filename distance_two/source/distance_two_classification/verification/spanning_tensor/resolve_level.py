"""Resolve grouped output tensors with legacy anchors and verify every physical cost."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys

from prove_groups import load_level, replay, sha

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'baseline'))
from run import check_matrix, exact_distance_and_coefficient, solve_width


def content_hash(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def save(path, value):
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile('w',dir=path.parent,delete=False) as temp:
        json.dump(value,temp,separators=(',',':'));temp.write('\n')
    Path(temp.name).replace(path)


def load_proofs(level, groups):
    proof=json.loads(groups.read_text());receipt,records,census=load_level(level)
    if proof['level_sha256']!=sha(level) or proof['receipt_sha256']!=sha(level.with_suffix('.receipt.json')) or proof['inputs']!=receipt['inputs']:
        raise ValueError('Grouping does not belong to this raw level')
    descriptors={entry['index']:entry for entry in proof['anchors']}
    witnesses=proof['anchor_and_basis_in_physical_logicals']
    if len(descriptors)!=len(proof['anchors']) or len(witnesses)!=len(records) or len(records)!=proof['records']:
        raise ValueError('Wrong number of grouping records')
    for i,(record,(anchor,basis)) in enumerate(zip(records,witnesses,strict=True)):
        if not 0<=anchor<=i or anchor not in descriptors or witnesses[anchor][0]!=anchor:
            raise ValueError('Invalid tensor anchor')
        entry=descriptors[anchor]
        replay(record,dict(grouped=True,q=entry['intrinsic_k'],key=entry['words'],basis_in_logical_rows=basis))
    if {a for a,_ in witnesses}!=set(descriptors): raise ValueError('Unused anchor')
    return receipt,records,census,witnesses,descriptors


def validate_canonical(value, q):
    words=value['output_words'];bits=q+math.comb(q,2)+math.comb(q,3)
    scheme='lexicographic' if q<=6 else 'pairing-product-graph-v1' if q<=11 else 'line-product-graph-v2'
    if not 1<=q<=13 or set(value)!={'canonicalization','output_words','intrinsic_k'} or value['intrinsic_k']!=q or value['canonicalization']!=scheme:
        raise ValueError('Unexpected canonical tensor scheme or dimension')
    if len(words)!=(bits+63)//64 or not any(words) or any(type(w)!=int or not 0<=w<2**64 for w in words) or words[-1]>>((bits-1)%64+1):
        raise ValueError('Invalid canonical tensor')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('level',type=Path);p.add_argument('groups',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--tensor',type=Path,required=True);p.add_argument('--workers',type=int,default=1)
    p.add_argument('--memory-gib',type=int,required=True);p.add_argument('--seconds',type=int,default=3600)
    p.add_argument('--domain',type=Path,required=True);p.add_argument('--task',type=int,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.cache.mkdir(parents=True,exist_ok=True);a.output.parent.mkdir(parents=True,exist_ok=True)
    receipt,records,census,witnesses,anchors=load_proofs(a.level,a.groups)
    domain=json.loads(a.domain.read_text());task=domain['tasks'][a.task];source=receipt['inputs']
    if source['domain_sha256']!=sha(a.domain) or task['index']!=a.task or any(task[k]!=source[k] for k in ('check_space_id','k','n','r','check_rows')):
        raise ValueError('Raw enumeration came from a different task or domain')
    maximum=max((r['intrinsic_k'] for r in records),default=1);reserve={13:24,12:12,11:6,10:2}.get(maximum,1)
    if not 1<=a.workers<=256 or a.workers*reserve>a.memory_gib or a.seconds<=0:raise ValueError('Insufficient tensor memory budget or invalid timeout')
    binary_hash=sha(a.tensor);build_path=a.tensor.with_suffix('.build.json');build=json.loads(build_path.read_text())
    if build['binary_sha256']!=binary_hash:raise ValueError('Tensor binary disagrees with build receipt')
    common=dict(tensor_worker_sha256=binary_hash,tensor_build_sha256=sha(build_path),level_sha256=receipt['stdout_sha256'],groups_sha256=sha(a.groups))
    def resolve(index):
        raw=records[index];path=a.cache/f'anchor-{index:06d}.json';inputs=dict(common,index=index,logical_rows=raw['logical_rows'])
        if path.exists():
            saved=json.loads(path.read_text());result=saved['result']
            if saved['inputs']!=inputs or saved['result_sha256']!=content_hash(result):raise ValueError('Changed cached anchor')
        else:
            command=[str(a.tensor.resolve()),str(raw['k']),*map(str,raw['logical_rows'])]
            result=json.loads(subprocess.check_output(command,text=True,timeout=a.seconds));validate_canonical(result,raw['intrinsic_k'])
            save(path,dict(inputs=inputs,result=result,result_sha256=content_hash(result)))
        validate_canonical(result,raw['intrinsic_k']);return index,result
    with ThreadPoolExecutor(max_workers=a.workers) as pool: canonical=dict(pool.map(resolve,anchors))
    candidates=[]
    for raw,(index,basis) in zip(records,witnesses,strict=True):
        n,k=raw['n'],raw['k'];rows=[format(v,f'0{n}b')[::-1] for v in raw['logical_rows']+raw['check_rows']]
        _,columns=check_matrix(rows,k);d,coefficient=exact_distance_and_coefficient(columns,k)
        if d!=raw['d_Z'] or d!=2 or coefficient!=raw['error_coefficient']:raise ValueError('Physical distance or weight-two coefficient differs')
        w,schedule=solve_width(rows,k);value=canonical[index]
        if raw['check_rows']==[(1<<n)-1] and w!=len(rows):raise ValueError('Width differs from unit-check final-cut lower bound')
        prefix='Q' if value['canonicalization']=='lexicographic' else 'GQ'
        key=prefix+str(value['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in value['output_words'])
        candidates.append(dict(raw,kind='candidate',N=len(rows),w=w,schedule=schedule,generator_matrix_rows=rows,output_id=key,**value))
    inputs=dict(task=task,domain_sha256=sha(a.domain),worker_sha256=source['worker_sha256'],mode='orbits',execution=dict(kind='explicit-quotient-basis-and-legacy-anchors',**common))
    proof=dict(grouping_path=str(a.groups),grouping_sha256=sha(a.groups),raw_level_path=str(a.level),raw_receipt_sha256=sha(a.level.with_suffix('.receipt.json')),
               source_hashes={str(x):sha(x) for x in (Path(__file__),HERE/'prove_groups.py',HERE.parents[1]/'baseline/run.py',HERE.parents[1]/'baseline/staged_production/candidate.py',HERE.parents[2]/'research/verification/width.py',HERE.parents[2]/'code/code/protocol_checks.py')},
               anchor_directory=str(a.cache),anchor_sha256s={str(i):sha(a.cache/f'anchor-{i:06d}.json') for i in anchors})
    answer=dict(schema='d2-logical-task-result-v1',inputs=inputs,census=census,candidates=candidates,worker_stdout_sha256=receipt['stdout_sha256'],grouping_evidence=proof)
    if a.output.exists():
        if json.loads(a.output.read_text())!=answer:raise ValueError('Existing final receipt differs')
    else:save(a.output,answer)
    print(len(records),'physical candidates resolved from',len(anchors),'legacy anchors')


if __name__=='__main__':main()
