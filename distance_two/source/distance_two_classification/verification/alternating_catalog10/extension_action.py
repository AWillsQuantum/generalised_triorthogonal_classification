"""Generate the quotient action for one-coordinate extensions of a nine-dimensional form."""
import argparse
from functools import reduce
from itertools import combinations
import json
from operator import xor
from pathlib import Path
import subprocess

from check_arrays import HERE, sha

D2 = HERE.parents[1]
PAIRS = list(combinations(range(9),2))
TRIPLES = list(combinations(range(9),3))


def read(path):
    return json.loads(path.read_bytes())


def rref(vectors):
    pivots = {}
    for v in vectors:
        v = reduce_by(v,pivots)
        if not v:continue
        p = v.bit_length()-1
        for k,old in pivots.items():
            if old>>p&1:pivots[k]=old^v
        pivots[p]=v
    return pivots


def reduce_by(v,pivots):
    for p in sorted(pivots,reverse=True):
        if v>>p&1:v^=pivots[p]
    return v


def apply(rows, word):
    return reduce(xor,(v for j,v in enumerate(rows) if word>>j&1),0)


def prepare(folder,entry):
    q9=D2/'verification/alternating_catalog9'
    table=D2/'results/alternating-nine-global-pareto.json'
    global9=read(table)
    assert global9['status']=='PASS' and global9['complete_for_all_input_lengths']
    universe=q9/'universe.json'
    assert sha(universe)==global9['evidence'][str(universe.relative_to(D2))]
    rec,=[v for v in read(universe)['records'] if v['catalog_entry']==entry]
    best,=[v for v in global9['protocols'] if v['catalog_entry']==entry]
    assert rec['protocol']['output_id']==best['output_id'] and best['intrinsic_k']==9
    rows=rec['protocol']['logical_rows'];g=[(rows[i]&rows[j]&rows[k]).bit_count()%2 for i,j,k in TRIPLES]
    assert all((x&y).bit_count()%2==0 for x in rows for y in rows)
    values={k for k,active in zip(TRIPLES,g,strict=True) if active}
    contractions=[sum((tuple(sorted((a,i,j))) in values)<<p for p,(i,j) in enumerate(PAIRS)) for a in range(9)]
    pivots=rref(contractions)
    assert len(pivots)==9
    free=[p for p in range(36) if p not in pivots]
    def project(v):
        v=reduce_by(v,pivots)
        return sum(((v>>p)&1)<<j for j,p in enumerate(free))
    actions=[]
    for A in rec['faithful_graph']['generators']:
        assert len(rref(A))==9
        image=[apply(rows,a) for a in A]
        assert [(image[i]&image[j]&image[k]).bit_count()%2 for i,j,k in TRIPLES]==g
        def transform(i,j):
            return sum(((((A[x]>>i)&(A[y]>>j))^((A[y]>>i)&(A[x]>>j)))&1)<<s for s,(x,y) in enumerate(PAIRS))
        images=[transform(i,j) for i,j in PAIRS]
        assert all(project(apply(images,c))==0 for c in contractions)
        action=[project(images[j]) for j in free]
        assert len(rref(action))==len(free)
        actions.append(action)
    assert len(free)==27 and actions
    folder.mkdir()
    action_path=folder/'action.txt'
    action_path.write_text(f'27 {len(actions)}\n'+''.join(' '.join(map(str,A))+'\n' for A in actions))
    doc=dict(status='PASS',catalog_entry=entry,hyperplane_output_id=best['output_id'],hyperplane_minimum=best['n'],
             restricted_physical_basis=rows,triple_bits=g,contractions=contractions,free_pair_indices=free,
             group_order=rec['faithful_graph']['group_order'],quotient_dimension=len(free),generator_count=len(actions),
             quotient_action_sha256=sha(action_path),nine_catalog_sha256=sha(universe),nine_frontier_sha256=sha(table),
             source_sha256=sha(Path(__file__)))
    if entry==53:
        cert=q9/'form53-lower-bound.json';c=read(cert)
        assert sha(cert)==global9['evidence'][str(cert.relative_to(D2))] and c['output_id']==best['output_id']
        assert best['n']==32==c['coset_weight_lower_bound']
        doc['minrank_certificate_sha256']=sha(cert)
    (folder/'action.json').write_text(json.dumps(doc,indent=2)+'\n')
    return doc


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--entry',type=int,default=53)
    args=parser.parse_args()
    assert __debug__
    doc=prepare(args.output,args.entry)
    exe=HERE/'hyperplane-build/extension-orbits'
    source=HERE/'extension_orbits.cpp'
    subprocess.run(['c++','-O3','-std=c++20',str(source),'-o',str(exe)],check=True)
    output=args.output/'orbits.txt'
    answer=subprocess.check_output([str(exe),str(args.output/'action.txt'),str(output)],text=True)
    count,covered=map(int,answer.split())
    entries=[tuple(map(int,line.split())) for line in output.read_text().splitlines()]
    assert len(entries)==count and entries[0]==(0,1) and sum(v for _,v in entries)==covered==1<<27
    assert [k for k,_ in entries]==sorted({k for k,_ in entries})
    assert all(doc['group_order']%v==0 for _,v in entries)
    receipt=dict(status='PASS',orbits=count,covered=covered,orbits_sha256=sha(output),
                 action_sha256=sha(args.output/'action.json'),native_sha256=sha(exe),native_source_sha256=sha(source))
    (args.output/'orbit-audit.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(count,covered,flush=True)
