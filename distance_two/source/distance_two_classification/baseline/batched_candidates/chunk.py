"""Compute a validated chunk without reopening or reparsing its full raw ledger."""
import argparse
import json
import os
from pathlib import Path
import signal
import time
from common import atomic,bindings,digest,load_staged


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('payload',type=Path);p.add_argument('--sha256',required=True)
    p.add_argument('--candidate-seconds',type=float,required=True);p.add_argument('--progress',type=Path,required=True);a=p.parse_args()
    if a.candidate_seconds<=0:raise ValueError('Candidate deadline must be positive')
    if digest(a.payload)!=a.sha256:raise ValueError('Chunk payload changed')
    d=json.loads(a.payload.read_text())
    if d['schema']!='d2-validated-candidate-chunk-v1':raise ValueError('Wrong chunk schema')
    m=load_staged(d['staged_root']);m['process_control'].install_handlers()
    if bindings(d['staged_root'])!=d['staged_sources']:raise ValueError('Frozen scientific source changed')
    if digest(__file__)!=d['batch_sources']['chunk.py'] or digest(Path(__file__).with_name('common.py'))!=d['batch_sources']['common.py']:raise ValueError('Chunk implementation changed')
    worker=Path(d['tensor_worker'])
    if digest(worker)!=d['tensor_worker_sha256']:raise ValueError('Tensor worker changed')
    receipt=d['level_receipt'];task=d['task'];operation=d['operation'];output=Path(d['output'])
    if operation not in ['canonical','width'] or any(receipt['inputs'][k]!=task[k] for k in ('check_space_id','n','r','k','check_rows')):raise ValueError('Wrong operation or level identity')
    if receipt['inputs']['domain_sha256']!=d['domain_sha256']:raise ValueError('Wrong raw domain')
    indices=[item['candidate_index'] for item in d['items']]
    if len(indices)!=len(set(indices)) or any(not isinstance(i,int) or not 0<=i<receipt['census']['nonzero_representatives'] for i in indices):raise ValueError('Invalid chunk candidate indices')
    def deadline(signum,frame):
        os.write(2,b'Candidate deadline expired; terminating owned process group.\n')
        os.kill(os.getpid(),signal.SIGTERM)
    signal.signal(signal.SIGALRM,deadline)
    done=[];started=time.monotonic()
    for item in d['items']:
        raw=item['raw'];index=item['candidate_index']
        if raw['kind']!='raw_candidate' or any(raw[k]!=task[k] for k in ('n','r','k','check_rows')):raise ValueError('Candidate belongs to another task')
        destination=m['pipeline'].candidate_path(output,task,index,operation)
        atomic(a.progress,dict(state='running',candidate_index=index,operation=operation,completed_indices=done,started_unix=time.time(),payload_sha256=a.sha256))
        signal.setitimer(signal.ITIMER_REAL,a.candidate_seconds)
        try:m['candidate'].compute(raw,receipt,operation,destination,worker if operation=='canonical' else None)
        finally:signal.setitimer(signal.ITIMER_REAL,0)
        done.append(index)
        atomic(a.progress,dict(state='running',candidate_index=None,operation=operation,completed_indices=done,payload_sha256=a.sha256))
    atomic(a.progress,dict(state='complete',operation=operation,completed_indices=done,elapsed_seconds=time.monotonic()-started,payload_sha256=a.sha256))
    return 0


if __name__=='__main__':raise SystemExit(main())
