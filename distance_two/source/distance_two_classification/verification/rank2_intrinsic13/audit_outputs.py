"""Independent physical coefficient/basis replay of the exact finite partition.

Imports no producer algebra or tensor codec. Positive maps are accepted only
after invertibility and all symmetric tensor coefficients are recomputed from
physical coordinate intersections. Descriptor inequality is backed separately
by the invariant-refinement proof and source review.
"""
import hashlib,json,os,pathlib,random,subprocess,time
H=pathlib.Path(__file__).resolve().parent
D=H.parents[1]
N=D/'results/rank2-intrinsic13-normalization32/normalization.json'
C=D/'results/engaging/rank2-intrinsic13-cross-e1dfd24694a327c7'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def rank(vs):
 b={}
 for x in vs:
  while x:
   p=x.bit_length()-1
   if p not in b:b[p]=x;break
   x^=b[p]
 return len(b)
def transformed(rows,basis):
 if len(rows)!=13 or len(basis)!=13 or any(type(v)is not int or not 0<v<8192 for v in basis)or rank(basis)!=13:raise ValueError('Singular/out-of-range basis')
 return [__import__('functools').reduce(int.__xor__,(rows[j]for j in range(13)if(v>>j)&1),0)for v in basis]
def coefficients(rows):
 bits=[]
 for i,x in enumerate(rows):
  bits.append(x.bit_count()%2)
  for j in range(i):bits.append((x&rows[j]).bit_count()%2)
  for j in range(i):
   for k in range(j+1,i):bits.append((x&rows[j]&rows[k]).bit_count()%2)
 return [sum(bits[j]<< (j-a)for j in range(a,min(a+64,len(bits))))for a in range(0,len(bits),64)]
def replay(rows,basis,words):
 if coefficients(transformed(rows,basis))!=words:raise ValueError('Physical basis does not give claimed tensor')
def main():
 started=time.monotonic();a=json.loads(N.read_bytes());physical=json.loads((H/'physical-seeds.json').read_bytes());seed=json.loads((H/'seed-audit.json').read_bytes())
 assert seed['status']=='PASS'and seed['physical_seeds_sha256']==sha(H/'physical-seeds.json')
 p=[r for r in physical if r['intrinsic_k']==13];assert len(p)==len(a['records'])==541
 cross=json.loads((C/'complete.json').read_bytes());identity=json.loads((C/'identity.json').read_bytes());assert cross['status']=='PASS'and cross['identity']==identity
 assert identity['input_sha256']==a['tensor_input_sha256']and identity['snapshot_sha256']==sha(D/'baseline/rank2_intrinsic13/crossover/manifest.json')
 assert sha(C/'build/normalize')==identity['worker_sha256']and sha(C/'build/normalize.build.json')==identity['build_sha256']
 assembled=[]
 for name,digest in sorted(cross['chunks'].items()):
  assert sha(C/name)==digest
  chunk=json.loads((C/name).read_bytes());assembled.extend(chunk['records'])
 assert assembled==cross['records']and len(assembled)==541
 fields=('q','initial_points','refinements','primal_points','colors','bounded','words')
 for i,(r,phys,linux)in enumerate(zip(a['records'],p,assembled,strict=True)):
  assert(r['task_index'],r['orbit_ordinal'],r['logical_rows'])==(phys['task_index'],phys['orbit_ordinal'],phys['logical_rows'])
  assert coefficients(r['logical_rows'])==r['words']
  assert {x:r['normalization'].get(x)for x in fields}=={x:linux.get(x)for x in fields}
  if linux['bounded']:
   replay(r['logical_rows'],linux['basis'],linux['words']);replay(r['logical_rows'],r['normalization']['basis'],r['normalization']['words'])
 descriptor=json.loads((H/'kernel-descriptor-complete.json').read_bytes());maps=json.loads((H/'positive-maps-v2.json').read_bytes());assert descriptor['complete']and descriptor['normalization_sha256']==sha(N)
 assert descriptor['indices']==a['unsupported_indices'];assert sorted(sum(descriptor['groups'],[]))==sorted(a['unsupported_indices'])
 assert descriptor['worker_sha256']==sha(H/'kernel-general13')and maps['binary_sha256']==sha(H/'positive-equivalence-v2')
 expected={(c[0],i)for c in descriptor['groups']for i in c[1:]};seen=set()
 for rec in maps['records']:
  u,v=rec['pair'];m=rec['result'];assert m['equivalent']and tuple(rec['pair'])in expected and tuple(rec['pair'])not in seen;seen.add((u,v))
  replay(a['records'][u]['logical_rows'],m['source_basis'],m['words']);replay(a['records'][v]['logical_rows'],m['target_basis'],m['words'])
 assert seen==expected
 # Verify the whole declared partition, not just its total number of buckets.
 keys=[packed(r['descriptor'])for r in descriptor['records']];partition={}
 for i,key in zip(descriptor['indices'],keys,strict=True):partition.setdefault(key,[]).append(i)
 assert list(partition.values())==descriptor['groups']and len(partition)==14
 # Hostile maps must fail the independent coefficient/basis replay.
 m=maps['records'][0];r=a['records'][m['pair'][0]];faults=0
 for basis,words in [(m['result']['source_basis'][:-1],m['result']['words']),([0]+m['result']['source_basis'][1:],m['result']['words']),([8192]+m['result']['source_basis'][1:],m['result']['words']),(m['result']['source_basis'],[m['result']['words'][0]^1]+m['result']['words'][1:])]:
  try:replay(r['logical_rows'],basis,words)
  except ValueError:faults+=1
  else:raise AssertionError('Malformed proof accepted')
 # Fresh deterministic, dense GL changes exercise the invariant descriptor and
 # positive search on all 31 unresolved physical flags, not implementation copies.
 rng=random.Random(320013);controls=[];lines=[];pairs=[]
 for idx in a['unsupported_indices']:
  basis=[1<<j for j in range(13)]
  for _ in range(130):u,v=rng.sample(range(13),2);basis[u]^=basis[v]
  rng.shuffle(basis);rows=transformed(a['records'][idx]['logical_rows'],basis);words=coefficients(rows)
  line='13 '+' '.join(map(str,words));lines.append(line);pairs.extend(['13 '+' '.join(map(str,a['records'][idx]['words'])),line]);controls.append(dict(index=idx,change_of_basis=basis,words=words))
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 out=subprocess.run([str(H/'kernel-general13')],input='\n'.join(lines)+'\n',text=True,capture_output=True,env=env,check=True,timeout=60)
 changed=list(map(json.loads,out.stdout.splitlines()));assert len(changed)==31
 for control,before,after in zip(controls,descriptor['records'],changed,strict=True):assert before['descriptor']==after['descriptor'];control['descriptor_sha256']=hashlib.sha256(packed(after['descriptor'])).hexdigest()
 out=subprocess.run([str(H/'positive-equivalence-v2'),'5','20000000'],input='\n'.join(pairs)+'\n',text=True,capture_output=True,env=env,check=True,timeout=180)
 positive=list(map(json.loads,out.stdout.splitlines()));assert len(positive)==31
 for control,m in zip(controls,positive,strict=True):
  assert m['equivalent'];rows=a['records'][control['index']]['logical_rows'];replay(rows,m['source_basis'],m['words']);replay(transformed(rows,control['change_of_basis']),m['target_basis'],m['words']);control['positive_map']=m
 output=dict(schema='d2-nonalternating13-independent-output-audit-v1',status='PASS',scope='Complete finite nonalternating intrinsic13 physical seed partition; source-reviewed invariants separate14 unsupported groups and explicit invertible maps prove every within-group equivalence. No assertion that these descriptors classify arbitrary future tensors.',physical_records=541,bounded_classes=len(a['bounded_classes']),unsupported_records=31,unsupported_classes=14,output_classes=380,exact_positive_maps=len(expected),random_gl_controls=controls,malformed_maps_rejected=faults,cross_platform_records=541,inputs={str(f.relative_to(D)):sha(f)for f in(N,H/'physical-seeds.json',H/'seed-audit.json',H/'kernel-descriptor-complete.json',H/'positive-maps-v2.json',C/'complete.json',C/'identity.json')},sources={f.name:sha(f)for f in(H/'audit_outputs.py',H/'kernel_general13.cpp',H/'kernel_general.hpp',H/'positive_equivalence.cpp',H/'normalize_pinned.cpp')},seconds=time.monotonic()-started)
 path=H/'output-audit.json';assert not path.exists();path.write_text(json.dumps(output,indent=2)+'\n');print(json.dumps({k:output[k]for k in('status','output_classes','exact_positive_maps','cross_platform_records','seconds')}))
if __name__=='__main__':main()
