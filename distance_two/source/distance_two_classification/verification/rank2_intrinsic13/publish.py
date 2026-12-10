"""Publish a guarded exact nonalternating intrinsic13 sector through n33."""
import csv,hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def rank(vs):
 b={}
 for x in vs:
  while x:
   p=x.bit_length()-1
   if p not in b:b[p]=x;break
   x^=b[p]
 return len(b)
def write(p,a):
 assert not p.exists();p.write_text(json.dumps(a,sort_keys=True,indent=2)+'\n')
def schedule(p):
 rows=p['logical_rows']+p['check_rows'];order=p['schedule']['order_1based'];assert sorted(order)==list(range(1,33));prefix=0;live=[]
 for j in order:
  suffix=((1<<32)-1)^prefix;prefix|=1<<(j-1);live.append(rank([r&prefix for r in rows])+rank([r&suffix for r in p['check_rows']])-2)
 assert max(live)==14
 return dict(width=14,order_1based=order,live_rows=live,rows_in_execution_order=[''.join(str((r>>(j-1))&1)for j in order)for r in rows])
def main():
 normalpath=D/'results/rank2-intrinsic13-normalization32/normalization.json';normal=json.loads(normalpath.read_bytes());seed=json.loads((H/'seed-audit.json').read_bytes());physical=json.loads((H/'physical-seeds.json').read_bytes());records=[r for r in physical if r['intrinsic_k']==13]
 output=json.loads((H/'output-audit.json').read_bytes());final=json.loads((H/'final-build-audit.json').read_bytes());desc=json.loads((H/'kernel-descriptor-complete.json').read_bytes());maps=json.loads((H/'positive-maps-v2.json').read_bytes())
 assert seed['status']==output['status']==final['status']=='PASS'and output['output_classes']==380 and seed['physical_seeds_sha256']==sha(H/'physical-seeds.json')
 for path,digest in output['inputs'].items():assert sha(D/path)==digest
 for name,digest in output['sources'].items():assert sha(H/name)==digest
 for path,digest in final['evidence'].items():assert sha(D/path)==digest
 assert len(records)==541 and desc['indices']==normal['unsupported_indices']
 classes={};covered=set();basis_identity=[1<<j for j in range(13)]
 for key,members in normal['bounded_classes'].items():
  w=normal['records'][members[0]]['normalization']['words'];assert key=='NQ13_'+''.join(f'{x:016x}'for x in w)
  classes[key]=dict(output_id=key,scheme='intrinsic-spanning-graph-cap2048-v1',globally_canonical_within_scheme=True,output_words=w,representative_index=min(members),members=[dict(index=i,to_output_basis=normal['records'][i]['normalization']['basis'])for i in members])
  for i in members:assert i not in covered;covered.add(i);assert normal['records'][i]['normalization']['words']==w
 mapby={tuple(m['pair']):m['result']for m in maps['records']};dby=dict(zip(desc['indices'],desc['records'],strict=True))
 for group in desc['groups']:
  anchor=group[0];descriptor=dby[anchor]['descriptor'];key='SQ13NA_through33_'+hashlib.sha256(packed(descriptor)).hexdigest();assert key not in classes
  members=[dict(index=anchor,source_basis=basis_identity,target_basis=basis_identity,comparison_words=normal['records'][anchor]['words'])]
  for i in group[1:]:m=mapby[anchor,i];members.append(dict(index=i,source_basis=m['source_basis'],target_basis=m['target_basis'],comparison_words=m['words']))
  classes[key]=dict(output_id=key,scheme='finite-nonalternating13-through33-v1',globally_canonical_within_scheme=False,scope=dict(exact_distance=2,maximum_input_length=33,intrinsic_dimension=13,nonalternating=True),output_words=normal['records'][anchor]['words'],representative_index=anchor,descriptor=descriptor,members=members,future_equivalence_rule='Descriptor equality alone is insufficient outside this exhaustive finite sector. Require explicit GL equivalence or a new complete finite separation proof; preserve this primary ID as an alias.')
  for i in group:assert i not in covered;covered.add(i)
 assert covered==set(range(541))and len(classes)==380
 identity=dict(schema='d2-nonalternating13-through33-identity-v1',scope='Exact finite intrinsic13 nonalternating output sector through input33. Bounded keys preserve the original normalizer; finite labels are guarded and are not universal descriptor hashes.',exact_distance=2,intrinsic_dimension=13,maximum_length=33,physical_records=541,classes=classes,normalization_sha256=sha(normalpath),descriptor_sha256=sha(H/'kernel-descriptor-complete.json'),maps_sha256=sha(H/'positive-maps-v2.json'))
 dest=D/'results/rank2-intrinsic13-v1';dest.mkdir(exist_ok=False);write(dest/'identity.json',identity)
 protocols=[]
 for key,c in sorted(classes.items()):
  i=c['representative_index'];p=records[i];n=normal['records'][i];assert p['logical_rows']==n['logical_rows']and p['task_index']==n['task_index']and p['orbit_ordinal']==n['orbit_ordinal'];allrows=p['logical_rows']+p['check_rows'];assert rank(allrows)==15
  checks=[sum(((r>>j)&1)<<z for z,r in enumerate(p['check_rows']))for j in range(32)];assert all(checks);error=sum(checks[i]==checks[j]for i in range(32)for j in range(i));assert error>0
  protocols.append(dict(kind='candidate',output_id=key,output_words=c['output_words'],canonicalization=c['scheme'],identity_scope='global-within-declared-normalizer'if c['globally_canonical_within_scheme']else'finite-nonalternating13-through33',n=32,N=15,w=14,k=13,r=2,intrinsic_k=13,d_Z=2,error_coefficient=error,logical_rows=p['logical_rows'],check_rows=p['check_rows'],orbit_size=p['orbit_size'],automorphism_order=p['automorphism_order'],schedule=schedule(p),generator_matrix_rows=[''.join(str((r>>j)&1)for j in range(32))for r in allrows],source_task_index=p['task_index'],source_orbit_ordinal=p['orbit_ordinal'],source_record_index=i))
 frontier=dict(schema='d2-nonalternating13-through33-sector-frontier-v1',complete_for_pareto_in_stated_sector=True,exact_distance=2,minimum_length=32,maximum_length=33,intrinsic_dimension=13,output_condition='nonalternating',output_equivalence='CNOT+S',minimised_costs=['n','N','w'],identity_sha256=sha(dest/'identity.json'),scope='All nonalternating intrinsic13 outputs through input33; this is not an all-output or all-task classification through33. Finite output IDs require the bound identity manifest.',protocols=protocols)
 write(dest/'frontier.json',frontier)
 with(dest/'frontier.csv').open('x',newline='')as f:
  out=csv.DictWriter(f,fieldnames=['output_id','n','N','w','d_Z','intrinsic_k','canonicalization']);out.writeheader();out.writerows({k:p[k]for k in out.fieldnames}for p in protocols)
 paths=[H/'PROOF.md',H/'block-audit.json',H/'seed-audit.json',H/'physical-seeds.json',H/'output-audit.json',H/'final-build-audit.json',H/'kernel-descriptor-complete.json',H/'positive-maps-v2.json',H/'build-final/kernel-general13.build.json',H/'build-final/positive-equivalence.build.json',D/'baseline/rank2_intrinsic13/derivation.json',D/'baseline/rank2_intrinsic13/domain32.json',D/'baseline/rank2_intrinsic13/plan32.json',D/'data/rank2-blocks-t1-through24/publication.json',D/'results/rank2-intrinsic13-seeds32/publication.json',D/'verification/selfdual_descent/MAXIMUM_N.md',D/'verification/rank2_gluing/width-exact-independent-math-review.json',normalpath,D/'results/engaging/rank2-intrinsic13-cross-e1dfd24694a327c7/complete.json']
 for name in('kernel_general13.cpp','kernel_general.hpp','positive_equivalence.cpp','normalize_pinned.cpp','build_final.py','audit_outputs.py','audit_final_build.py','audit_seeds.py','audit_blocks.py','publish.py'):paths.append(H/name)
 cert=dict(schema='d2-nonalternating13-through33-sector-certification-v1',status='PASS',complete_for_pareto_in_stated_sector=True,maximum_length=33,exact_distance=2,intrinsic_dimension=13,output_condition='nonalternating',first_input_length=32,pareto_triple=[32,15,14],maximal_t1_flags=603,intrinsic13_flags=541,bounded_classes=366,finite_classes=14,output_classes=380,frontier_triples=380,frontier_sha256=sha(dest/'frontier.json'),csv_sha256=sha(dest/'frontier.csv'),identity_sha256=sha(dest/'identity.json'),evidence={str(p.relative_to(D)):sha(p)for p in paths},scope=frontier['scope'])
 write(dest/'certification.json',cert);print(json.dumps(dict(status='PASS',classes=380,certificate_sha256=sha(dest/'certification.json'))))
if __name__=='__main__':main()
