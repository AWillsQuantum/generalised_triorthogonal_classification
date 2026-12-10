"""Finish maximum-row protocols and replay the tensor basis and block-order schedule."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'selfdual_descent'))
from unit_level import packed, publish, sha
from unit_tensor import replay
sys.path.insert(0,str(D2.parent/'code/code'))
from protocol_checks import check_matrix,exact_distance_and_coefficient
from width import schedule


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path)
    p.add_argument('--tensor',type=Path,required=True);p.add_argument('--seconds',type=int,default=2400)
    args=p.parse_args();base=args.folder;summary=json.loads((base/'summary.json').read_bytes())
    source=args.tensor.resolve();binary=sha(source);build=source.with_suffix('.build.json')
    assert json.loads(build.read_bytes())['binary_sha256']==binary
    proofs=[]
    directory=base/'tensor-witnesses';directory.mkdir(exist_ok=True)
    for index,count in summary['nonempty'].items():
        j=int(index);file=base/'proofs'/f'level-{j:06}.json';assert sha(file)==summary['proof_sha256'][index]
        level=json.loads(file.read_bytes());task=level['inputs']['task']
        n,r,k=task['n'],task['r'],task['k'];fibres=level['fibres']
        order=[i+1 for block in fibres for i in block]
        assert sorted(order)==list(range(1,n+1))
        candidates=[];witnesses=[]
        for i,raw in enumerate(level['raw_candidates']):
            output=directory/f'tensor-{j:06}-{i:04}.json'
            if output.exists():
                stored=json.loads(output.read_bytes())
                assert stored['raw']==raw and stored['tensor_sha256']==binary
            else:
                value=json.loads(subprocess.run([str(source),'--witness',str(k),*map(str,raw['logical_rows'])],
                    capture_output=True,text=True,check=True,timeout=args.seconds).stdout)
                replay(raw,value)
                stored=dict(raw=raw,tensor_sha256=binary,value=value)
                publish(output,packed(stored))
            canon=replay(raw,stored['value']);witnesses.append(sha(output))
            rows=[format(w,f'0{n}b')[::-1] for w in [*raw['logical_rows'],*raw['check_rows']]]
            _,columns=check_matrix(rows,k);assert len(set(columns))==n
            assert exact_distance_and_coefficient(columns,k)==(2,raw['error_coefficient'])
            witness=schedule(rows,k,order);assert witness['width']==k+1
            name=('Q' if canon['canonicalization']=='lexicographic' else 'GQ')+str(canon['intrinsic_k'])+'_'+''.join(f'{w:016x}' for w in canon['output_words'])
            candidates.append(dict(raw,kind='candidate',canonicalization=canon['canonicalization'],output_words=canon['output_words'],
                output_id=name,generator_matrix_rows=rows,N=k+r,w=k+1,schedule=witness))
        assert len(candidates)==count
        result=dict(schema='d2-logical-task-result-v1',inputs=dict(task=task,domain_sha256=level['inputs']['domain_sha256'],
               mode='orbits',worker_sha256=level['inputs']['worker_sha256'],execution=dict(kind='maximum-row-syndrome-block-decomposition',
               tensor_worker_sha256=binary)),census=level['census'],candidates=candidates,block_census_proof_sha256=sha(file),
               block_width_evidence=dict(physical_verifier_sha256=sha(Path(__file__)),tensor_build_sha256=sha(build),
                   tensor_basis_proof_sha256=witnesses,theorem_sha256=level['inputs']['theorem_sha256']))
        dest=base/f'task-{j:06}-orbits.json';publish(dest,packed(result));proofs.append(sha(dest))
        print(j,count,'canonical outputs and literal block schedules verified',flush=True)
    assert len(list(base.glob('task-*-orbits.json')))==summary['completed_raw']
    publish(base/'complete.json',packed(dict(nonempty_receipts=proofs,raw_summary_sha256=sha(base/'summary.json'),
            completed=summary['completed_raw'],candidates=summary['candidates'])))


if __name__=='__main__':main()
