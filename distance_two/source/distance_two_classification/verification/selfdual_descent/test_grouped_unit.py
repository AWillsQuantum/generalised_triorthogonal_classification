"""Compare grouped-anchor and direct canonical witnesses on a complete small unit level."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

D2=Path(__file__).resolve().parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('destination',type=Path)
    p.add_argument('--n',type=int,default=16);p.add_argument('--descend',type=int,default=1)
    a=p.parse_args();n=a.n;top=n//2-1;assert n in [8,10,12,14,16,18,20] and 0<=a.descend<top
    package=D2/'baseline/selfdual_descent';folder=a.destination.resolve();folder.mkdir(parents=True,exist_ok=True)
    source=D2/'results/saturated-n28/small-catalogues.json'
    codes=json.loads(source.read_bytes())['classes'][str(n)]
    def row(w):return '[GF(2)|'+','.join(str(w>>i&1) for i in range(n))+']'
    cat=folder/f'{n}.magma'
    cat.write_text('codes:=[PowerStructure(CodeLinFld)|'+','.join(f'LinearCode<GF(2),{n}|'+','.join(row(w) for w in code)+'>' for code in codes)+'];\n')
    raw=folder/'level';k=top-a.descend
    task=dict(n=n,k=k,r=1,index=0,supported=True,check_rows=[(1<<n)-1],check_space_id=f'unit{n}-regression')
    spec=folder/'task.json';spec.write_text(json.dumps(dict(task=task,domain_sha256=hashlib.sha256(json.dumps(task,sort_keys=True).encode()).hexdigest()))+'\n')
    def run(*args):subprocess.run([sys.executable,'-B',*map(str,args)],check=True)
    for level in range(top,k-1,-1):
        source_arg=['--catalogue',cat] if level==top else ['--parent',raw/f'q{level+1:02}-ledger.jsonl']
        run(package/'unit_level.py',n,level,raw,'--worker',package/'build/worker',*source_arg)
    tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    common=[raw,spec,folder/'grouped','--helpers',D2/'verification/spanning_tensor','--tensor',tensor,
            '--group',D2/'baseline/grouped_levels/build-final/group-worker','--shards',3]
    for phase,shard in [('group',0),('solve',0),('solve',1),('solve',2),('assemble',0)]:
        run(package/'grouped_unit.py',phase,*common,'--shard',shard)
    for extra in [[],['--assemble']]:
        run(package/'unit_tensor.py',raw,k,spec,'--output',folder/'direct','--tensor',tensor,*extra)
    grouped,direct=[json.loads((folder/x/'task-000000-orbits.json').read_bytes()) for x in ('grouped','direct')]
    assert grouped['census']==direct['census'] and grouped['candidates']==direct['candidates']
    m=grouped['descent_evidence'];out=dict(status='PASS',n=n,k=k,orbits=grouped['census']['representatives'],
        candidates=len(grouped['candidates']),anchors=m['anchors'],source_catalogue_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    (folder/'comparison.json').write_text(json.dumps(out,indent=2)+'\n');print(out)


if __name__=='__main__':main()
