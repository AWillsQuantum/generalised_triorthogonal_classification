"""Exact unit-block S_n cosets in Sp(q,2), q6/q8, with physical configurations."""
import hashlib,json,subprocess,time
from itertools import combinations
from pathlib import Path
from catalogues import sha,read,publish
from algebra import combine
HERE=Path(__file__).resolve().parent;WORKER=HERE/'pairs_native/unit-cosets'
def representatives(action):
 n=action['n'];q=2*action['t'];assert n==q+2 and q in(6,8)and action['rows']==[(1<<n)-1]
 Q=action['quotient_basis'];basis=[(1<<n)-1,*Q];coordinates={combine(basis,v):v>>1 for v in range(1<<len(basis))};assert len(coordinates)==1<<(n-1)
 points=sorted(coordinates[(1<<i)|(1<<j)]for i,j in combinations(range(n),2));assert len(set(points))==n*(n-1)//2
 tokens=[q,n,action['quotient_image_order'],len(action['quotient_generators']),*(x for matrix in action['quotient_generators']for x in matrix),len(points),*points];payload=' '.join(map(str,tokens))+'\n'
 binding=dict(worker_sha256=sha(WORKER),build_sha256=sha(WORKER.with_suffix('.build.json')),input_sha256=hashlib.sha256(payload.encode()).hexdigest(),action_sha256=hashlib.sha256(json.dumps(action,sort_keys=True,separators=(',',':')).encode()).hexdigest())
 path=HERE/'pairs_native/cache'/('unit-'+binding['input_sha256']+'.json')
 if path.exists():doc=read(path);assert doc['binding']==binding
 else:
  start=time.monotonic();cp=subprocess.run([str(WORKER)],input=payload,text=True,capture_output=True,timeout=300,check=True);doc=dict(binding=binding,result=json.loads(cp.stdout),elapsed_seconds=time.monotonic()-start);publish(path,doc)
 result=doc['result'];assert result['pair_count']==result['group_order']**2 and sum(r['labelled_pairs']for r in result['representatives'])==result['pair_count'];return dict(result,native_cache_sha256=sha(path),native_binding=binding)
if __name__=='__main__':
 actions=read(HERE.parents[1]/'data/rank2-block-actions-t4-final.json')['records']
 for n,t in((8,3),(10,4)):
  result=representatives(actions[f'n{n:02}-t{t:02}.json:0']);print(n,t,len(result['representatives']),result['target_coset_counts'],flush=True)
