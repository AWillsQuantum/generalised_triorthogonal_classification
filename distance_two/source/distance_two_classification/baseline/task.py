"""Execute one exact logical task and retain all projective nonzero output witnesses."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def atomic_json(path, value):
    temporary = path.with_name(path.name + f".tmp-{os.getpid()}")
    with temporary.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
    temporary.replace(path)

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from run import solve_width, check_matrix, exact_distance_and_coefficient


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path)
    p.add_argument('index',type=int)
    p.add_argument('output',type=Path)
    p.add_argument('--worker',type=Path,default=HERE/'worker')
    p.add_argument('--count-only',action='store_true')
    args=p.parse_args()
    domain=json.loads(args.domain.read_text())
    task=domain['tasks'][args.index]
    assert task['index']==args.index
    if not task['supported']:
        raise RuntimeError('Logical dimension exceeds canonicalizer capacity, task remains unresolved')
    args.output.mkdir(parents=True,exist_ok=True)
    mode='count' if args.count_only else 'orbits'
    stem=f'task-{args.index:06d}-{mode}'
    manifest=dict(task=task,mode=mode,domain_sha256=digest(args.domain),worker_sha256=digest(args.worker),
                  source_sha256={str(p.relative_to(HERE)):digest(p) for p in (HERE/'task.py',HERE/'run.py')})
    identity_path=args.output/(stem+'.inputs.json')
    if identity_path.exists():
        if json.loads(identity_path.read_text())!=manifest:
            raise RuntimeError('Task result belongs to different inputs')
    else:
        with identity_path.open('x') as f:
            json.dump(manifest,f,indent=2)
            f.write('\n')
    result_path=args.output/(stem+'.json')
    if result_path.exists():
        print(result_path)
        return
    command=[str(args.worker),str(task['n']),str(task['k']),mode,*map(str,task['check_rows'])]
    started=time.monotonic()
    native_path=args.output/(stem+'.jsonl')
    if native_path.exists():
        native_text=native_path.read_text()
    else:
        native_temporary=native_path.with_name(native_path.name+f'.tmp-{os.getpid()}')
        with native_temporary.open('x') as stream:
            subprocess.run(command,text=True,stdout=stream,check=True)
        native_text=native_temporary.read_text()
        native_temporary.replace(native_path)
    native_digest=hashlib.sha256(native_text.encode()).hexdigest()
    records=[json.loads(line) for line in native_text.splitlines()]
    census=records[-1]
    assert census['kind']=='census' and all(census[k]==task[k] for k in ('n','r','k'))
    progress_path=args.output/(stem+'.progress.json')
    candidates=[]
    if progress_path.exists():
        progress=json.loads(progress_path.read_text())
        assert progress['worker_stdout_sha256']==native_digest
        candidates=progress['candidates']
    for record in records[len(candidates):-1]:
        assert record['kind']=='candidate'
        masks=record['logical_rows']+record['check_rows']
        rows=[format(x,f"0{task['n']}b")[::-1] for x in masks]
        _,columns=check_matrix(rows,task['k'])
        distance,coefficient=exact_distance_and_coefficient(columns,task['k'])
        assert distance==2 and coefficient==record['error_coefficient']
        w,schedule=solve_width(rows,task['k'])
        record.update(N=len(rows),w=w,generator_matrix_rows=rows,schedule=schedule)
        record['output_id']=('Q' if record['canonicalization']=='lexicographic' else 'GQ')+str(record['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in record['output_words'])
        candidates.append(record)
        atomic_json(progress_path,dict(worker_stdout_sha256=native_digest,candidates=candidates))
    result=dict(schema='d2-logical-task-result-v1',inputs=manifest,census=census,candidates=candidates,
                elapsed_seconds=time.monotonic()-started,worker_stdout_sha256=native_digest)
    atomic_json(result_path,result)
    print(result_path)


if __name__=='__main__':
    main()
