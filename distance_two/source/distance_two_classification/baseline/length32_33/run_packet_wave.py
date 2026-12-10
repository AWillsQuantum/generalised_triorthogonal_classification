"""Resolve one disjoint lane of independently verified nonunit tasks, sharing each raw prefix."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def write_record(path, obj):
    data=(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
    if path.exists():
        assert path.read_bytes()==data
    else:
        tmp=path.with_suffix('.partial')
        tmp.write_bytes(data);tmp.replace(path)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wave',type=Path);p.add_argument('baseline',type=Path)
    p.add_argument('raw',type=Path);p.add_argument('tensor',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--lane',type=int,required=True);p.add_argument('--lanes',type=int,required=True);p.add_argument('--workers',type=int,required=True)
    a=p.parse_args()
    assert __debug__ and 0<=a.lane<a.lanes and a.workers>0
    wave=json.loads(a.wave.read_bytes());checks=defaultdict(list);seen=set()
    for entry in wave['entries']:
        packet=entry['packet'];task=packet['task']
        assert task['index'] not in seen and task['k']<=6 and task['r']>=2
        seen.add(task['index'])
        assert packet['domain_sha256']==wave['domain_sha256'] and packet['index_manifest_sha256']==wave['index_sha256']
        checks[task['check_space_id']].append(entry)
    groups=[v for i,(_,v) in enumerate(sorted(checks.items())) if i%a.lanes==a.lane]
    a.output.mkdir(parents=True,exist_ok=True)
    def resolve(entries):
        complete=[]
        for entry in sorted(entries,key=lambda e:-e['packet']['task']['k']):
            packet=entry['packet'];task=packet['task'];idx=task['index']
            folder=a.output/'bound-inputs'/str(idx);folder.mkdir(parents=True,exist_ok=True)
            write_record(folder/'task.json',packet);write_record(folder/'proof.json',entry['proof'])
            write_record(folder/'publication.json',dict(schema='d2-bound-task-sample-v1',packet_sha256=sha(folder/'task.json'),
                proof_sha256=sha(folder/'proof.json'),index_manifest_sha256=packet['index_manifest_sha256'],task_index=idx,
                proof_reason=[],generator_sha256=wave['generator_sha256'],independent_verifier_sha256=wave['verifier_sha256']))
            cmd=[sys.executable,'-B',str(Path(__file__).with_name('packet_worker.py')),str(folder),str(a.baseline),str(a.raw),str(a.tensor),str(a.output)]
            subprocess.run(cmd,check=True,timeout=1800)
            final=a.output/f'task-{idx:06}-orbits.json'
            complete.append([idx,sha(final)])
        return complete
    with ThreadPoolExecutor(max_workers=a.workers) as workers:
        receipts=[row for group in workers.map(resolve,groups) for row in group]
    write_record(a.output/'wave-complete.json',dict(wave_sha256=sha(a.wave),driver_sha256=sha(Path(__file__)),
        lane=a.lane,lanes=a.lanes,receipt_hashes=sorted(receipts)))
    print(f'Completed {len(receipts)} indexed tasks in {len(groups)} nonunit check spaces',flush=True)


if __name__=='__main__':main()
