"""Select a finite, reproducible set of inexpensive nonunit check spaces from a published index."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys

D2 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(D2/'baseline/indexed_domain'))
sys.path.insert(0, str(D2/'analysis'))
from domain import Domain, sha
from propose_logical_pruning import analyse, reasons
from verify_logical_pruning import independently_applicable, verify_analysis


def encoded(record):
    return (json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('n',type=int,choices=[32,33])
    p.add_argument('--checks',type=int,default=32)
    p.add_argument('--seed',type=int,default=1)
    p.add_argument('--min-rank',type=int,default=4)
    p.add_argument('--max-quotient',type=int,default=10)
    args=p.parse_args()
    assert args.checks>0 and args.max_quotient<=10
    rng=random.Random(args.seed)
    chosen=[];seen=set();histogram=Counter()
    with Domain(D2/'data'/f'tasks{args.n}-indexed') as dom:
        total=dom.metadata['check_space_counts_by_length'][str(args.n)]
        for ordinal in rng.sample(range(total),total if total<30000 else 30000):
            _,start,stop,check=next(dom.checks(args.n,ordinal,ordinal+1))
            if check['r']<args.min_rank:continue
            info=analyse(check)
            if info['collision'] or info['quotient_dimension']>args.max_quotient:continue
            verify_analysis(check,info)
            tasks=list(dom.tasks(start,stop))
            kept=[]
            for task in tasks:
                a=reasons(task,info);b=independently_applicable(task,info)
                assert a==b
                if not a:kept.append(task['k'])
            selected=[task for task in tasks if task['k'] in kept and task['k']<=6]
            if not selected:continue
            histogram[check['r']]+=1
            proof=dict(check_space_id=check['id'],analysis=info,global_task_start=start,retained_k=kept)
            for task in sorted(selected,key=lambda t:-t['k']):
                assert task['index'] not in seen;seen.add(task['index'])
                packet=dom.packet(task['index'])
                chosen.append(dict(packet=packet,proof=proof))
            if sum(histogram.values())==args.checks:break
        if not chosen:raise RuntimeError('No retained tasks found in finite sample')
        payload=encoded(dict(length=args.n,scope='Finite nonunit task selection, each independently checked against the original global domain.',
            domain_sha256=dom.domain_sha256,index_sha256=dom.index_sha256,selector_sha256=sha(Path(__file__)),parameters=vars(args),
            generator_sha256=sha(D2/'analysis/propose_logical_pruning.py'),verifier_sha256=sha(D2/'analysis/verify_logical_pruning.py'),
            checks_by_rank=dict(histogram),entries=chosen))
    target=D2/'staging'/('packet-wave-n'+str(args.n)+'-'+hashlib.sha256(payload).hexdigest()[:16]);target.mkdir(exist_ok=True)
    path=target/'wave.json'
    if path.exists():assert path.read_bytes()==payload
    else:path.write_bytes(payload)
    print(target.name,len(chosen),dict(histogram),flush=True)


if __name__=='__main__':main()
