"""Independent exact matrix-group order via deterministic Schreier closure."""
import json
from math import prod
from pathlib import Path
import sys
import time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'intrinsic_normalization'))
from independent_audit import sha

def apply(matrix,x):
    y=0
    while x:
        b=x&-x;y^=matrix[b.bit_length()-1];x^=b
    return y
def compose(a,b):return tuple(apply(a,x) for x in b)
def inverse(a):
    pivots={}
    for i,x in enumerate(a):
        c=1<<i
        while x:
            b=x.bit_length()-1
            if b not in pivots:pivots[b]=(x,c);break
            v,d=pivots[b];x^=v;c^=d
        assert x
    result=[]
    for i in range(len(a)):
        x=1<<i;c=0
        while x:
            v,d=pivots[x.bit_length()-1];x^=v;c^=d
        result.append(c)
    return tuple(result)

def order(generators,q):
    identity=tuple(1<<i for i in range(q));strong=set(map(tuple,generators));strong.discard(identity)
    rounds=0
    while True:
        rounds+=1;trans=[];inverse_trans=[];level_generators=[]
        for i in range(q):
            gs=sorted(g for g in strong if g[:i]==identity[:i]);level_generators.append(gs)
            base=1<<i;representatives={base:identity};queue=[base]
            for x in queue:
                for g in gs:
                    y=apply(g,x)
                    if y not in representatives:representatives[y]=compose(g,representatives[x]);queue.append(y)
            trans.append(representatives);inverse_trans.append({v:inverse(g) for v,g in representatives.items()})
        added=False
        for i in range(q):
            if added:break
            for x,t in trans[i].items():
                if added:break
                for g in level_generators[i]:
                    y=apply(g,x);residue=compose(inverse_trans[i][y],compose(g,t))
                    for j in range(i+1,q):
                        if residue==identity:break
                        value=residue[j]
                        if value not in inverse_trans[j]:
                            assert residue not in strong
                            strong.add(residue);added=True;break
                        residue=compose(inverse_trans[j][value],residue)
                    if added:break
                    assert residue==identity
        if not added:return dict(order=prod(len(v) for v in trans),orbit_lengths=[len(v) for v in trans],closure_rounds=rounds,strong_generators=len(strong))

def main():
    maximum=int(sys.argv[1]) if len(sys.argv)>1 else 8;source=HERE/f'audit-through{maximum}.json';data=json.loads(source.read_bytes())
    begun=time.monotonic();records=[]
    for row in data['records']:
        result=order(row['group']['generators'],row['q']);assert result['order']==row['group']['group_order']
        records.append(dict(output_id=row['output_id'],q=row['q'],**result))
    certificate=json.loads((HERE.parents[1]/'results/through27-certification.json').read_bytes())
    assert certificate['complete_within_scope'] and certificate['maximum_input_length']==27
    assert certificate['evidence']['results/frontier-through27.json']==sha(HERE.parents[1]/'results/frontier-through27.json')
    for relative,digest in data['sources'].items():assert sha(HERE.parents[1]/relative)==digest
    build=json.loads((HERE/'build.json').read_bytes())
    for path,digest in build['libraries'].items():assert sha(Path(path))==digest
    artifact=dict(status='PASS',mass_audit_sha256=sha(source),source_sha256=sha(Path(__file__)),records=records,
        exact_graph_orders_independently_recomputed=True,certified_witness_frontier_hash_bound=True,elapsed_seconds=time.monotonic()-begun)
    target=HERE/f'independent-group-orders-through{maximum}.json';assert not target.exists();target.write_text(json.dumps(artifact,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',groups=len(records),elapsed_seconds=artifact['elapsed_seconds'])))
if __name__=='__main__':main()
