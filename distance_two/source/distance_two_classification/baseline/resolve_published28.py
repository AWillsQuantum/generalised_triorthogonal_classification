"""Finish published Engaging raw levels locally with the existing exact candidate pipeline."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys
import time

D2=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(D2/'baseline/staged_production'))
import pipeline
from candidate import compute,load_level


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def resolve(args):
    t,domain,source,level,dest,raw_worker,tensor=args
    receipt,records,census=load_level(level)
    assert receipt['inputs']['worker_sha256']==sha(raw_worker)
    assert all(receipt['inputs'][k]==t[k] for k in ('r','n','k','check_rows','check_space_id'))
    assert receipt['inputs']['domain_sha256']==domain
    for i,raw in enumerate(records):
        for op in ('canonical','width'):
            compute(raw,receipt,op,pipeline.candidate_path(dest,t,i,op),tensor if op=='canonical' else None)
    assert pipeline.assemble(t,domain,raw_worker,tensor,dest)
    actual=dest/f'task-{t["index"]:06}-orbits.json'
    return dict(index=t['index'],path=str(actual.relative_to(D2)),sha256=sha(actual),candidates=len(records))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frontier',type=Path)
    p.add_argument('--maximum-candidates',type=int,default=64);p.add_argument('--maximum-intrinsic',type=int,default=8)
    p.add_argument('--workers',type=int,default=3);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    assert not a.report.exists() and __debug__ and a.workers>0
    frontier=json.loads(a.frontier.read_bytes());source=D2/'baseline/tasks27-28.json';dh=sha(source)
    assert dh==frontier['domain_sha256']
    domain=json.loads(source.read_bytes())
    missing=frontier['coverage']['28']['missing_tasks']
    wanted={(t['check_space_id'],t['k']):t for i in missing if (t:=domain['tasks'][i])}
    raw_worker=D2/'verification/spanning_tensor/engaging-build/raw-worker-layers'
    tensor=D2/'baseline/marked_layers/production-build-reviewed/tensor-worker-q13'
    for path in [raw_worker,tensor]:assert sha(path)==json.loads(path.with_suffix('.build.json').read_bytes())['binary_sha256']
    rh=sha(raw_worker);root=D2/'results/local28-published';root.mkdir(exist_ok=True)
    found={};prior=[]
    for campaign in sorted((D2/'results/engaging').glob('*28*')):
        folder=campaign/'raw-cache'
        if not folder.exists():continue
        for f in sorted(folder.glob('*/q??.receipt.json')):
            r=json.loads(f.read_bytes());inputs=r['inputs'];t=wanted.get((inputs['check_space_id'],inputs['k']))
            if t is None or inputs['worker_sha256']!=rh or t['index'] in found:continue
            assert inputs['domain_sha256']==dh and all(t[k]==inputs[k] for k in ('n','r','k','check_rows'))
            if r['census']['nonzero_representatives']>a.maximum_candidates:continue
            raw=f.with_suffix('').with_suffix('.jsonl')
            assert sha(raw)==r['stdout_sha256']
            if any(row['intrinsic_k']>a.maximum_intrinsic for s in raw.open() if (row:=json.loads(s))['kind']=='raw_candidate'):continue
            dest=root/campaign.name;dest.mkdir(exist_ok=True)
            link=dest/'raw-cache'
            if not link.exists():link.symlink_to(os.path.relpath(folder,dest),target_is_directory=True)
            assert link.resolve()==folder.resolve()
            found[t['index']]=(t,dh,campaign,raw,dest,raw_worker,tensor)
    work=sorted(found.values(),key=lambda args:(args[3].stat().st_size,args[0]['index']))
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for row in pool.map(resolve,work,chunksize=1):prior.append(row)
    a.report.write_text(json.dumps(dict(complete=True,domain_sha256=dh,frontier_sha256=sha(a.frontier),source_sha256=sha(Path(__file__)),
        maximum_candidates=a.maximum_candidates,maximum_intrinsic=a.maximum_intrinsic,completed=len(prior),
        candidates=sum(r['candidates'] for r in prior),receipts=prior),indent=1)+'\n')
    print(len(prior),'resolved tasks;',sum(r['candidates'] for r in prior),'candidate protocols',flush=True)


if __name__=='__main__':main()
