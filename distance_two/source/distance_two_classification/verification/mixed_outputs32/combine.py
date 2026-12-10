"""Combine explicit tensor bases for the two disjoint parts of a verified length-32 inventory."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import os

from group_raw import read,sha

D2=Path(__file__).resolve().parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('inventory',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();assert __debug__
    inv=read(args.inventory);digest=sha(args.inventory);assert inv['status']=='PASS' and inv['n']==32
    out=args.output;out.mkdir(parents=True,exist_ok=True);counts=Counter();receipts={};sources={}
    for site in ('laptop','engaging'):
        root=D2/'results'/site/'mixed32-tensor-members-v1';source=root/('publication-'+digest[:16]+'.json')
        d=read(source);assert d['status']=='PASS' and d['inventory_sha256']==digest and d['common']['site']==site
        assert d['common']['source_sha256']==sha(Path(__file__).with_name('group_raw.py'))
        sources[site]=dict(common=d['common'],manifest_sha256=sha(source),manifest=str(source.relative_to(D2)))
        for i in d['zero_tasks']:
            key=str(i);assert key not in receipts and inv['tasks'][key][2]==0;receipts[key]=None
        for key,h in d['receipts'].items():
            assert key not in receipts;receipts[key]=h
            file=root/f'task-{int(key):08}.json.gz';assert sha(file)==h
            doc=json.loads(gzip.decompress(file.read_bytes()));v=inv['tasks'][key];who=doc['identity']
            assert who==dict(d['common'],task_index=int(key),raw_file=v[0],raw_sha256=v[1],candidates=v[2])
            members=doc['members'];assert len(members)==v[2]
            for tag,basis in members:
                q,words=tag.split('_')
                assert len(basis)==int(q) and len(words)%16==0
                counts[tag]+=1
            dest=out/file.name
            if dest.exists():assert sha(dest)==h
            else:os.link(file,dest)
    assert receipts.keys()==inv['tasks'].keys() and sum(counts.values())==inv['candidate_orbits']
    result=dict(schema='d2-cross-task-explicit-tensor-members-v1',n=32,status='PASS',complete_physical_length=inv['complete_raw_length'],
                inventory_sha256=digest,bindings=sources,candidate_orbits=sum(counts.values()),unique_keys=len(counts),
                keys=dict(sorted(counts.items())),receipts=receipts,combiner_sha256=sha(Path(__file__)))
    path=out/'publication.json';blob=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    if path.exists():assert path.read_bytes()==blob
    else:path.write_bytes(blob)
    print(len(receipts),sum(counts.values()),len(counts),flush=True)


if __name__=='__main__':main()
