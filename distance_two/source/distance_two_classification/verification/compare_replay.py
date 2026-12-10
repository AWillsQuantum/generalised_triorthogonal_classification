"""Compare two cluster replays at raw-level and resolved physical-orbit granularity."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline/marked_layers'))
from compare_receipts import compare
from compare_raw_levels import signature
from candidate import load_level


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path);p.add_argument('replica',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--checker',type=Path,default=D2/'baseline/marked_layers/production-build-reviewed/marked-flag-key')
    p.add_argument('--expect-raw',type=int,required=True);p.add_argument('--expect-tasks',type=int,required=True)
    a=p.parse_args();raw={};tasks={};inventory={}
    def same_domain(left,right,fields):
        assert all(left[field]==right[field] for field in fields)
    for file in sorted(a.replica.glob('raw-cache/*/q*.jsonl')):
        rel=file.relative_to(a.replica);old=a.reference/rel
        lr,lc,lz=load_level(old);rr,rc,rz=load_level(file)
        same_domain(lr['inputs'],rr['inputs'],('domain_sha256','check_space_id','n','r','k','check_rows'))
        assert lz==rz
        if lr['stdout_sha256']==rr['stdout_sha256']:mode='identical bytes'
        elif Counter(json.dumps(x,sort_keys=True) for x in lc)==Counter(json.dumps(x,sort_keys=True) for x in rc):mode='identical physical records'
        else:
            assert signature(lc,a.checker)==signature(rc,a.checker)
            mode='equivalent marked physical flags'
        raw[str(rel)]=dict(reference_sha256=lr['stdout_sha256'],replica_sha256=rr['stdout_sha256'],comparison=mode,candidates=len(rc))
    for file in sorted(a.replica.glob('task-*-orbits.json')):
        old=a.reference/file.name;l=json.loads(old.read_bytes());r=json.loads(file.read_bytes())
        same_domain(l['inputs'],r['inputs'],('task','domain_sha256','mode'))
        assert r['census']==l['census'] and r['census']['nonzero_representatives']==len(r['candidates'])
        if l['candidates']==r['candidates']:mode='identical scientific records'
        else:assert compare(old,file,a.checker)['passed'];mode='equivalent physical flags and costs'
        tasks[file.name]=dict(reference_sha256=sha(old),replica_sha256=sha(file),comparison=mode,candidates=len(r['candidates']))
    assert len(raw)==a.expect_raw and len(tasks)==a.expect_tasks
    result=dict(status='PASS',as_of_utc=datetime.now(timezone.utc).isoformat(),reference=str(a.reference),replica=str(a.replica),
        reference_raw_levels=len(list(a.reference.glob('raw-cache/*/q*.jsonl'))),matched_raw_levels=len(raw),
        matched_raw_candidates=sum(x['candidates'] for x in raw.values()),reference_tasks=len(list(a.reference.glob('task-*-orbits.json'))),
        matched_resolved_tasks=len(tasks),matched_resolved_candidates=sum(x['candidates'] for x in tasks.values()),
        raw_comparisons=dict(Counter(x['comparison'] for x in raw.values())),task_comparisons=dict(Counter(x['comparison'] for x in tasks.values())),
        verifier_sha256=sha(Path(__file__)),raw=raw,tasks=tasks)
    if a.output.exists():raise ValueError('Use a fresh comparison output')
    a.output.write_text(json.dumps(result,indent=1)+'\n')
    print({k:v for k,v in result.items() if k not in ('raw','tasks')},flush=True)


if __name__=='__main__':main()
