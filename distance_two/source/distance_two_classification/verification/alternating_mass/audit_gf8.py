"""Independent replay of the explicit length30 trace-determinant witness."""
import importlib.util
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'intrinsic_normalization'))
from independent_audit import image,terms,tensor,intrinsic,rank,sha
from independent_physical import physical_words
from schreier import order
spec=importlib.util.spec_from_file_location('gf8_replay',D2/'baseline/projective_processing/verify.py');replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)

def mul(x,y):
    z=0
    while y:
        if y&1:z^=x
        y>>=1;x<<=1
        if x&8:x^=11
    return z
def trace(x):return x^mul(x,x)^mul(mul(x,x),mul(x,x))
def main():
    path=HERE/'gf8-n30-witness.json';document=json.loads(path.read_bytes());row=document['protocol'];logical=row['logical_rows'];n=row['n'];q=row['k']
    assert n==30 and q==row['intrinsic_k']==9 and row['r']==1 and row['N']==row['w']==10
    assert row['check_rows']==[(1<<n)-1] and rank(logical+row['check_rows'])==10
    assert all(0<x<1<<n and x.bit_count()%2==0 for x in logical)
    assert all((x&y).bit_count()%2==0 for x in logical for y in logical)
    assert len({tuple((x>>j)&1 for x in logical) for j in range(n)})==n
    assert row['d_Z']==2 and row['error_coefficient']==n*(n-1)//2
    assert all(len({mul(x,y) for y in range(8)})==8 for x in range(1,8))
    expected=[]
    for a,b,c in terms(9):
        expected.append(trace(mul(mul(1<<(a%3),1<<(b%3)),1<<(c%3))) if len({a//3,b//3,c//3})==3 else 0)
    words=[sum(v<<i for i,v in enumerate(expected[start:start+64])) for start in range(0,len(expected),64)]
    assert physical_words(logical)==words and intrinsic(tensor(9,words))==9
    legacy=document['old_graph_witness'];assert image(9,words,legacy['witness']['basis_in_logical_rows'])==row['output_words']==legacy['output_words']
    assert row['output_id']=='GQ9_'+''.join(f'{v:016x}' for v in row['output_words']) and legacy['canonicalization']=='pairing-product-graph-v1'
    group=document['abstract_target']['group'];assert image(9,words,group['basis'])==group['words']
    for g in group['generators']:assert image(9,words,g)==words
    assert order(group['generators'],9)['order']==group['group_order']==49448448
    replay.replay_schedule(row,row)
    worker=D2/'baseline/length30_31/build-local/tensor-worker-length31';build=json.loads(worker.with_suffix('.build.json').read_bytes());assert sha(worker)==build['binary_sha256']
    checked_sources=0
    for relative,digest in build['inputs']['sources'].items():assert sha(D2.parent/relative)==digest;checked_sources+=1
    result=dict(status='PASS',witness_sha256=sha(path),verifier_sha256=sha(Path(__file__)),legacy_binary_sha256=sha(worker),
        legacy_build_sha256=sha(worker.with_suffix('.build.json')),legacy_build_sources_rechecked=checked_sources,
        exact_automorphism_order=group['group_order'],n=30,N=10,w=10,output_id=row['output_id'],
        scope='Exact existence and legacy output identity; no proof of minimum input length or full q9 sector saturation.')
    output=HERE/'gf8-n30-audit.json';assert not output.exists();output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
