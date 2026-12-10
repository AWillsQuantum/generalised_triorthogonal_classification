"""Publish complete projective orbit streams for a finite set of check spaces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def publish(path,data):
    if path.exists():
        assert path.read_bytes()==data,path
        return
    tmp=path.with_name(path.name+f'.tmp-{os.getpid()}')
    tmp.write_bytes(data);tmp.replace(path)

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()

def capture(group,exe,out,common,threads):
    h=group['check_space_id'];tasks=group['tasks'];first=tasks[0]
    assert all(t['check_space_id']==h and t['n']==first['n'] and t['check_rows']==first['check_rows'] for t in tasks)
    assert first['n']==28 and 2<=first['r']<=4 and first['r']==len(first['check_rows'])
    target=max(t['k'] for t in tasks);folder=out/h;folder.mkdir(exist_ok=True,parents=True)
    inputs=dict(common,check_space_id=h,check_rows=first['check_rows'],n=first['n'],target_k=target,required_tasks=tasks)
    done=folder/'complete.json'
    if done.exists():
        audit=json.loads(done.read_bytes());assert audit['inputs']==inputs
        assert all(sha(folder/name)==digest for name,digest in audit['levels'].items());return
    cmd=[str(exe),str(first['n']),str(target),*map(str,first['check_rows'])]
    env=dict(os.environ,D2_PREFIX_THREADS=str(threads),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    start=time.monotonic();levels={};expected=1;count=weight=0;lines=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,env=env) as proc:
        for line in proc.stdout:
            record=json.loads(line)
            assert all(record[k]==v for k,v in [('n',first['n']),('r',first['r']),('k',expected)])
            lines.append(line)
            if record['kind']=='raw_candidate':
                assert record['check_rows']==first['check_rows'] and record['d_Z']==2 and record['orbit_size']>0
                count+=1;weight+=record['orbit_size']
            else:
                assert record['kind']=='projective_census' and record['mode']=='orbits'
                assert not {'weighted_subspaces','representatives'}.intersection(record)
                assert count==record['nonzero_representatives'] and weight==record['weighted_nonzero']
                assert record['projective_representatives']>=count and record['weighted_projective']>=weight
                name=f'q{expected:02}.jsonl';publish(folder/name,b''.join(lines));levels[name]=sha(folder/name)
                expected+=1;count=weight=0;lines=[]
        assert proc.wait()==0
    assert expected==target+1 and not lines
    publish(done,encoded(dict(schema='d2-coincident-column-projective-levels-v1',inputs=inputs,levels=levels)))
    print(h,target,round(time.monotonic()-start,3),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('lane',type=Path);p.add_argument('worker',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=1);p.add_argument('--threads',type=int,default=1);a=p.parse_args()
    assert __debug__ and min(a.workers,a.threads)>0
    exe=a.worker.resolve();build=exe.with_suffix('.build.json')
    assert sha(exe)==json.loads(build.read_bytes())['binary_sha256']
    spec=json.loads(a.lane.read_bytes());common=dict(domain_sha256=spec['domain_sha256'],lane_sha256=sha(a.lane),
        binary_sha256=sha(exe),build_sha256=sha(build),driver_sha256=sha(Path(__file__)))
    assert len(spec['groups'])==len({g['check_space_id'] for g in spec['groups']})
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(lambda g:capture(g,exe,a.output,common,a.threads),spec['groups']))

if __name__=='__main__':main()
