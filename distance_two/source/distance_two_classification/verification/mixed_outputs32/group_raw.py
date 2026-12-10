"""Group a finite length-32 raw inventory into explicitly verified common tensor bases."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def read(p):return json.loads(p.read_bytes())


def install(worker,helper):
    global WORKER,REPLAY
    WORKER=worker;sys.path.insert(0,str(helper.parent))
    from prove_groups import replay
    REPLAY=replay


def group(spec):
    idx,record,raw_path,out,identity=spec;path=out/f'task-{idx:08}.json.gz'
    path_id=dict(identity,task_index=idx,raw_file=record[0],raw_sha256=record[1],candidates=record[2])
    if path.exists():
        data=json.loads(gzip.decompress(path.read_bytes()))
        assert data['identity']==path_id and len(data['members'])==record[2]
        return idx,sha(path)
    assert sha(raw_path)==record[1]
    entries=[];batch=[]
    def add():
        data=''.join(' '.join(map(str,r['logical_rows']))+'\n' for r in batch)
        run=subprocess.run([str(WORKER),'64'],input=data,text=True,capture_output=True,check=True,timeout=300)
        for r,line in zip(batch,run.stdout.splitlines(),strict=True):
            q,words,basis=REPLAY(r,json.loads(line))
            entries.append((str(q)+'_'+''.join(f'{w:016x}' for w in words),basis))
        batch.clear()
    with raw_path.open() as stream:
        for line in stream:
            r=json.loads(line)
            if r['kind']=='projective_census':
                assert r['n']==32 and r['nonzero_representatives']==record[2] and not stream.readline()
                break
            assert r['kind']=='raw_candidate' and r['n']==32 and r['r']>1
            batch.append(r)
            if len(batch)==128:add()
    if batch:add()
    assert len(entries)==record[2]
    doc=dict(identity=path_id,members=entries);temp=path.with_suffix(f'.tmp-{os.getpid()}')
    temp.write_bytes(gzip.compress(json.dumps(doc,separators=(',',':')).encode(),compresslevel=4,mtime=0));temp.replace(path)
    return idx,sha(path)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('inventory',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--site',choices=('engaging','laptop'),required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--worker',type=Path,required=True);p.add_argument('--helper',type=Path,required=True)
    p.add_argument('--workers',type=int,required=True);a=p.parse_args()
    assert __debug__ and a.workers>0
    inventory=read(a.inventory)
    assert inventory['status']=='PASS' and inventory['schema']=='d2-mixed-site-physical-census-v1' and inventory['n']==32
    assert sha(a.helper)=='8760cab14749bc6cb30300356b69d6445003dd048af645b6a800afc5a0c9228e'
    binary=sha(a.worker);build=a.worker.with_suffix('.build.json')
    assert binary==read(build)['binary_sha256']
    out=a.output.resolve();out.mkdir(exist_ok=True,parents=True)
    identity=dict(source_sha256=sha(Path(__file__)),worker_sha256=binary,build_sha256=sha(build),helper_sha256=sha(a.helper),site=a.site)
    work=[];zeros=[]
    for tag,v in inventory['tasks'].items():
        path=Path(v[0]);idx=int(tag)
        is_cluster=path.parts[:2]==('results','engaging')
        if is_cluster!=(a.site=='engaging'):continue
        if not v[2]:zeros.append(idx);continue
        raw=a.root.joinpath(*path.parts[2:]) if is_cluster else a.root/path
        work.append((idx,v,raw,out,identity))
    work.sort(key=lambda x:-x[1][2])
    with ProcessPoolExecutor(max_workers=a.workers,initializer=install,initargs=(a.worker.resolve(),a.helper.resolve())) as pool:
        receipts=dict(pool.map(group,work,chunksize=1))
    result=dict(schema='d2-length32-mixed-explicit-group-shard-v1',status='PASS',inventory_sha256=sha(a.inventory),common=identity,
                tasks=len(work)+len(zeros),zero_tasks=sorted(zeros),positive_tasks=len(receipts),
                physical=sum(x[1][2] for x in work),receipts=receipts)
    target=out/('publication-'+sha(a.inventory)[:16]+'.json')
    temp=target.with_suffix('.tmp');temp.write_text(json.dumps(result,separators=(',',':'))+'\n');temp.replace(target)
    print(result['tasks'],result['physical'],len(receipts),flush=True)


if __name__=='__main__':main()
