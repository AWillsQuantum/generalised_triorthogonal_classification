"""Independently check raw RREF and closed-form symplectic orbit weights."""
import argparse
import hashlib
import json
from math import prod
from pathlib import Path
import subprocess


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--result-dir',type=Path,required=True)
    p.add_argument('--domain',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    domain=json.loads(args.domain.read_text())
    checks={row['id']:row for row in domain['check_spaces']}
    final=json.loads((args.result_dir/'frontier.json').read_text())
    reports=[]
    for census in final['censuses']:
        check=checks[census['check_space_id']]
        n,r,q=census['n'],census['r'],census['k']
        row=dict(n=n,r=r,k=q,check_space_id=check['id'],weighted_subspaces=census['weighted_subspaces'])
        if r==1:
            m=n//2-1
            expected=0 if q>m else prod(2**(2*m-i)-2**i for i in range(q))//prod(2**q-2**i for i in range(q))
            assert expected==census['weighted_subspaces']
            row['symplectic_formula']=expected
        if census['weighted_subspaces']<=1_000_000 and n<=14:
            command=[str(args.worker),str(n),str(q),'count',*map(str,check['check_rows'])]
            raw=json.loads(subprocess.check_output(command,text=True))
            for field in ('weighted_subspaces','weighted_projective','weighted_nonzero'):
                assert raw[field]==census[field],(check['id'],q,field)
            row['raw_rref']=raw
        reports.append(row)
    result=dict(schema='d2-small-independent-counts-v1',worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest(),
                frontier_sha256=hashlib.sha256((args.result_dir/'frontier.json').read_bytes()).hexdigest(),checks=reports)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(sum('symplectic_formula' in r for r in reports),'symplectic counts;',sum('raw_rref' in r for r in reports),'raw RREF checks')


if __name__=='__main__':
    main()
