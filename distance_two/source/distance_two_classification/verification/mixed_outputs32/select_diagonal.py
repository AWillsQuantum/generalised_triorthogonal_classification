"""Detect all retained check spaces in which a logical vector can have odd weight."""
import argparse
from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path

from group_raw import read,sha

D2=Path(__file__).resolve().parents[2]


def represent(products,target):
    pivots={}
    for j,v in enumerate(products):
        coefficients=1<<j
        while v.bit_length() in pivots:
            p,c=pivots[v.bit_length()];v^=p;coefficients^=c
        if v:pivots[v.bit_length()]=v,coefficients
    coefficients=0
    while target and target.bit_length() in pivots:
        p,c=pivots[target.bit_length()];target^=p;coefficients^=c
    return None if target else coefficients


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('inventory',type=Path)
    parser.add_argument('output',type=Path);a=parser.parse_args();assert __debug__ and not a.output.exists()
    inv=read(a.inventory);assert inv['status']=='PASS' and inv['n']==32
    base=D2/'data/selected32-complete';groups=base/'groups.jsonl'
    prior=D2/'verification/indexed_domain/selected32-33-audit.json'
    seal=next(r for r in read(prior)['lengths'] if r['n']==32)
    assert seal['selection_groups_sha256']==sha(groups)==read(base/'publication.json')['groups_sha256']
    possible=[];witnesses={};missing={};all_ids=set()
    for line in groups.open():
        g=json.loads(line);H=g['check_space']['check_rows'];key=g['check_space']['id']
        products=[x&y for x,y in combinations_with_replacement(H,2)]
        active=represent(products,(1<<32)-1)
        ids=[p['task']['index'] for p in g['task_packets']]
        assert all_ids.isdisjoint(ids);all_ids.update(ids)
        if active is None:
            possible.extend(ids);need=[i for i in ids if str(i) not in inv['tasks']]
            if need:missing[key]=need
        else:
            value=0
            for j,v in enumerate(products):
                if active>>j&1:value^=v
            assert value==(1<<32)-1
            witnesses[key]={'check_rows':H,'product_coefficients':active,'indices':ids}
    assert len(all_ids)==seal['retained_tasks']==len(possible)+sum(len(r['indices']) for r in witnesses.values())
    result=dict(status='PASS',n=32,retained=len(all_ids),possibly_nonzero_diagonal_indices=sorted(possible),
                forced_zero_diagonal_check_spaces=witnesses,physical_streams_outstanding=missing,
                proof='For a logical vector x, its dot product with every product of two check rows vanishes. If a sum of these products equals the all-ones row, then the physical weight of x is even and T(x,x,x)=0 for every x.',
                source_sha256=sha(Path(__file__)),selection_sha256=sha(groups),selection_audit_sha256=sha(prior),physical_inventory_sha256=sha(a.inventory))
    a.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(possible),len(all_ids)-len(possible),missing,flush=True)


if __name__=='__main__':main()
