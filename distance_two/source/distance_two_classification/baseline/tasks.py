"""Produce deterministic logical tasks from complete check-space census JSONL files."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sources', nargs='+',type=Path)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    checks=[]
    exclusions=[]
    tasks=[]
    for source in args.sources:
        for line in source.read_text().splitlines():
            record=json.loads(line)
            if record['kind']!='check_space':
                continue
            n,r=record['n'],record['r']
            rows=record['check_rows']
            points=[sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)]
            if len(points)==len(set(points)):
                exclusions.append(dict(n=n,r=r,check_rows=rows,reason='distinct check syndromes imply distance at least three'))
                continue
            identity='n'+str(n)+'-r'+str(r)+'-'+hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:16]
            checks.append(dict(id=identity,n=n,r=r,check_rows=rows))
            for q in range(1,n//2-r+1):
                tasks.append(dict(index=len(tasks),check_space_id=identity,n=n,r=r,k=q,check_rows=rows,
                                  supported=q<=10))
    result=dict(schema='d2-logical-task-domain-v1',sources={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in args.sources},
                check_spaces=checks,excluded_distinct_syndrome_spaces=exclusions,tasks=tasks,
                unsupported_tasks=[t['index'] for t in tasks if not t['supported']])
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(len(checks),'check spaces;',len(tasks),'logical tasks;',len(result['unsupported_tasks']),'unsupported')


if __name__=='__main__':
    main()
