"""Resolve indexed nonunit checks in separate checkpointed raw and candidate stages."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import sys
import time


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def validate(group, domain_hash, index_hash):
    check=group['check_space']
    assert check['r']>=2 and check['n'] in (32,33)
    tasks=[]
    for packet in group['task_packets']:
        t=packet['task']
        assert packet['schema']=='d2-bound-task-packet-v1' and packet['domain_sha256']==domain_hash and packet['index_manifest_sha256']==index_hash
        assert t['supported'] and t['check_space_id']==check['id'] and t['index']==group['global_task_start']+t['k']-1
        assert 0<t['k']<=14 and all(t[name]==check[name] for name in ('n','r','check_rows'))
        tasks.append(t)
    assert [t['k'] for t in tasks]==group['retained_k'] and len(tasks)==len(set(t['index'] for t in tasks))
    return tasks


def run_check(item):
    group, domain_hash, index_hash, a = item
    tasks=validate(group,domain_hash,index_hash)
    check=group['check_space']
    sys.path.insert(0,str(a.baseline/'staged_production'))
    from candidate import compute,load_level
    from raw_stage import native_prefix,read_cache,identity,atomic_json
    from pipeline import assemble,candidate_path
    folder=a.output/'raw-cache'/check['id']
    folder.mkdir(parents=True,exist_ok=True)
    complete=[];deferred=[];missing=[]
    start=time.monotonic()
    raw_state=None
    # A retry can read completed stages while an unrelated job is still running.
    with (folder/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if a.phase=='raw':
            report=native_prefix(a.raw,tasks[0],max(t['k'] for t in tasks),domain_hash,a.output,a.raw_seconds,a.threads)
            raw_state=report['state']
        worker_hash=sha(a.raw)
        for t in tasks:
            idx=t['index'];k=t['k']
            final=a.output/f'task-{idx:06}-orbits.json'
            cache=read_cache(folder,identity(t,domain_hash,worker_hash))
            if cache is None:
                missing.append(idx)
                continue
            level=folder/f'q{k:02}.jsonl'
            if final.exists():
                assert assemble(t,domain_hash,a.raw,a.tensor,a.output)
                complete.append(idx)
                continue
            count=cache['census']['nonzero_representatives']
            if count:
                if a.phase=='raw' and count>a.quick_candidates:
                    deferred.append(idx)
                    continue
                receipt,records,_=load_level(level)
                if a.phase=='raw' and max(r['intrinsic_k'] for r in records)>a.quick_dimension:
                    deferred.append(idx)
                    continue
                for i,raw in enumerate(records):
                    for op in ('canonical','width'):
                        compute(raw,receipt,op,candidate_path(a.output,t,i,op),a.tensor if op=='canonical' else None)
            assert assemble(t,domain_hash,a.raw,a.tensor,a.output)
            complete.append(idx)
    result=dict(check=check['id'],raw_state=raw_state,complete=complete,deferred=deferred,missing=missing,
                seconds=round(time.monotonic()-start,3),phase=a.phase,domain_sha256=domain_hash,
                producer_sha256=sha(Path(__file__)),lane_sha256=sha(a.lane))
    atomic_json(a.output/(check['id']+'-'+a.phase+'.json'),result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lane',type=Path);p.add_argument('baseline',type=Path)
    p.add_argument('raw',type=Path);p.add_argument('tensor',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--phase',choices=('raw','solve'),required=True)
    p.add_argument('--workers',type=int,required=True);p.add_argument('--threads',type=int,default=1)
    p.add_argument('--raw-seconds',type=int,default=1800);p.add_argument('--quick-candidates',type=int,default=12)
    p.add_argument('--quick-dimension',type=int,default=8)
    a=p.parse_args()
    assert __debug__ and min(a.workers,a.threads,a.raw_seconds)>0 and a.quick_candidates>=0
    for key in ['lane','baseline','raw','tensor','output']:
        setattr(a,key,getattr(a,key).resolve())
    for binary in [a.raw,a.tensor]:
        assert json.loads(binary.with_suffix('.build.json').read_bytes())['binary_sha256']==sha(binary)
    lane=json.loads(a.lane.read_bytes());groups=lane['groups'];dh=lane['domain_sha256'];ih=lane['index_manifest_sha256']
    ids=[t['index'] for g in groups for t in validate(g,dh,ih)]
    assert groups and ids==lane['indices'] and len(ids)==len(set(ids)) and len(groups)==len(set(g['check_space']['id'] for g in groups))
    a.output.mkdir(exist_ok=True,parents=True)
    began=time.time_ns();reports=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for r in pool.map(run_check,[(g,dh,ih,a) for g in groups],chunksize=1):
            reports.append(r)
            print(r['check'],r['raw_state'],len(r['complete']),len(r['deferred']),len(r['missing']),r['seconds'],flush=True)
    summary=dict(lane_sha256=sha(a.lane),worker_sha256=sha(Path(__file__)),domain_sha256=dh,jobs=len(reports),
        total_tasks=len(ids),resolved=sum(len(r['complete']) for r in reports),unprocessed_raw=sum(len(r['deferred']) for r in reports),
        missing_raw=sum(len(r['missing']) for r in reports))
    dest=a.output/f'run-{a.phase}-{began}.json';dest.write_text(json.dumps(summary,indent=2)+'\n')
    print(summary,flush=True)
    if summary['missing_raw'] or (a.phase=='solve' and summary['unprocessed_raw']):raise SystemExit(1)


if __name__=='__main__':main()
