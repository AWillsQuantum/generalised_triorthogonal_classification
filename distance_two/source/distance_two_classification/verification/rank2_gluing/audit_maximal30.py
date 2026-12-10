"""Independent complete n30 rank2 nonalternating maximal-parent domain audit."""
import hashlib,json
from collections import Counter,defaultdict
from itertools import combinations_with_replacement
from math import factorial,prod,comb
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def rank(rows):
 piv={}
 for v in rows:
  while v:
   b=v.bit_length()-1
   if b not in piv:piv[b]=v;break
   v^=piv[b]
 return len(piv)
def intrinsic(L):
 pairs=[a&b for a,b in combinations_with_replacement(L,2)];return rank(sum(((r&p).bit_count()%2)<<i for i,p in enumerate(pairs))for r in L)
def sp(t):return 2**(t*t)*prod(2**(2*i)-1 for i in range(1,t+1))
def words(rows):
 out=[0]
 for r in rows:out +=[v^r for v in out]
 return out
lanes={};Hgroups={}
for site in('engaging_rank2','perlmutter_rank2'):
 p=D2/f'baseline/projective_intervals/domain30/{site}.json';lanes[str(p.relative_to(D2))]=sha(p)
 for g in read(p)['groups']:assert g['check_space_id']not in Hgroups;Hgroups[g['check_space_id']]=g
assert len(Hgroups)==16
laneaudit=D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json';v=read(laneaudit);assert v['passed']and all(v['input_sha256'][p]==h for p,h in lanes.items())
expected=set();fibres={};unit=[];empty=[]
for h,g in Hgroups.items():
 H=g['tasks'][0]['check_rows'];synd=[sum((r>>j&1)<<i for i,r in enumerate(H))for j in range(30)];assert 0 not in synd and rank(H)==2
 sizes=sorted(Counter(synd).values());fibres[h]=sizes
 if 2**30-1 in words(H):assert len(sizes)==2;unit.append(h);continue
 assert len(sizes)==3 and all(m%2==0 for m in sizes)
 if 4 in sizes and 6 in sizes:empty.append(h);continue
 ts=[1]if 4 in sizes else[2]if 6 in sizes else range(1,min(sizes)//2)
 for t in ts:expected.add((h,t))
assert len(unit)==4 and len(empty)==1 and len(expected)==18
paths=[];publications={}
for folder in('rank2-gluing-n30-t1','rank2-gluing-n30-t2-six','rank2-gluing-n30-t2-large','rank2-gluing-n30-t3-large'):
 p=D2/'results'/folder/'publication.json';pub=read(p);assert pub['status']=='PASS';publications[str(p.relative_to(D2))]=sha(p)
 for h,d in pub['proofs'].items():
  path=p.parent/h/'proof.json';assert sha(path)==d;paths.append(path)
paths.append(D2/'results/rank2-gluing-n30-t4/proof.json')
final_actions=read(D2/'data/rank2-block-actions-t4-final.json');assert final_actions['records']==read(D2/'data/rank2-block-actions-t4.json')['records']
selected={};zero=[];count=0
for path in paths:
 proof=read(path);task=proof['task'];h=task['check_space_id'];t=proof['t'];assert task in Hgroups[h]['tasks']and task['n']==30 and task['r']==2 and task['k']==13-t
 if isinstance(proof.get('source_sha256'),dict):assert all(sha(D2/p)==d for p,d in proof['source_sha256'].items())
 assert sha(D2/'baseline/selfdual_descent/build/worker')==proof['native_sha256'] and sha(D2/'baseline/selfdual_descent/build/worker.build.json')==proof['native_build_sha256']
 H=task['check_rows'];F=proof['fibres'];assert sorted(sum(F,[]))==list(range(30))and sorted(map(len,F))==fibres[h]
 for block in F:assert len({sum((r>>j&1)<<i for i,r in enumerate(H))for j in block})==1
 sizes=list(map(len,F));labelled=int(min(sizes)>=2*t+2)
 for m in sizes:
  if not labelled:continue
  if m<2*t+2:labelled=0;continue
  root='rank2-blocks-t1'if t==1 else'rank2-blocks-t2'if t==2 else'rank2-blocks-t4';p=D2/f'data/{root}/n{m:02}-t{t:02}.json'
  block=read(p);mass=0
  for c in block['codes']:
   D=c['rows'];Q=c['quotient_basis'];W=words(D);assert rank(D)==m//2-t and (1<<m)-1 in W and min(w.bit_count()for w in W if w)>=4
   assert all((a&b).bit_count()%2==0 for a in D for b in D+Q)and rank(D+Q)==len(D)+2*t
   assert all((a&b).bit_count()%2==int(i//2==j//2 and i!=j)for i,a in enumerate(Q)for j,b in enumerate(Q))
   assert factorial(m)%c['automorphism_order']==0;mass+=factorial(m)//c['automorphism_order']
  assert mass==block['minimum_weight4_labelled_mass'];labelled*=mass
 labelled*=sp(t)**2;assert labelled==proof['exact_labelled_seed_mass']
 records=proof['orbits'];assert len({tuple(r['key'])for r in records})==len(records)==proof['representatives'] and sum(r['orbit_size']for r in records)==labelled
 support=prod(factorial(m)for m in sizes)*prod(factorial(c)for c in Counter(sizes).values());assert support==proof['support_order']
 nativepath=path.parent/'native.json'
 if records:
  native=read(nativepath);assert native['records']==records and native['footer']['kind']=='complete'and native['footer']['distinct']==len(records)and native['footer']['support_order']==support
 for r,raw in zip(records,proof['raw_candidates'],strict=True):
  L=r['logical_rows'];full=H+L;assert len(L)==task['k']and rank(full)==15-t and all(row.bit_count()%2==0 for row in full)
  assert all((a&b&check).bit_count()%2==0 for check in H for a in full for b in full)
  assert len({sum((a>>j&1)<<i for i,a in enumerate(full))for j in range(30)})==30
  assert rank(sum(((a&b).bit_count()%2)<<i for i,b in enumerate(L))for a in L)==2*t
  assert raw['logical_rows']==L and raw['check_rows']==H and raw['intrinsic_k']==intrinsic(L)>0 and raw['d_Z']==2 and raw['error_coefficient']==sum(comb(m,2)for m in sizes)
  assert r['automorphism_order']*r['orbit_size']==support and raw['orbit_size']==r['orbit_size']
 if not records:zero.append((h,t));continue
 assert(h,t)in expected and(h,t)not in selected
 selected[h,t]=dict(t=t,k=task['k'],proof=str(path.relative_to(D2)),proof_sha256=sha(path),representatives=len(records),labelled_mass=labelled);count+=len(records)
assert set(selected)==expected and count==755
proofs=['verification/rank2_gluing/INDEPENDENT_PROOF_CHECKLIST.md','verification/rank2_gluing/small-fibres-audit.json','verification/rank2_gluing/seed-admission-audit.json','verification/rank2_gluing/quotient-native-independent-review.json','verification/rank2_gluing/t2-large-n28-control.json','verification/rank2_gluing/t3-large-n28-control.json','results/rank2-gluing-n30-t4/control.json','results/n30-rank2-unit-containing-pareto-exclusions.json','analysis/rank2-fibre-exclusions30.json']
evidence={p:sha(D2/p)for p in proofs};evidence.update(lanes);evidence.update(publications);evidence[str(laneaudit.relative_to(D2))]=sha(laneaudit)
groups=[]
for h in sorted({h for h,t in selected}):groups.append(dict(check_space_id=h,check_rows=Hgroups[h]['tasks'][0]['check_rows'],tasks=Hgroups[h]['tasks'],fibres=fibres[h],strata=[selected[h,t]for hh,t in sorted(selected)if hh==h]))
report=dict(schema='d2-complete-rank2-nonalternating-maximal-seed-domain-v1',status='PASS',n=30,r=2,exact_distance=2,domain_sha256=v['domain_sha256'],index_manifest_sha256=v['index_manifest_sha256'],proof_manifest_sha256=v['proof_manifest_sha256'],groups=groups,groups_count=11,strata=18,maximal_flags=755,unit_containing_h=unit,projectively_empty_h=empty,evidence=evidence,producer_sha256=sha(Path(__file__).resolve()),full_n30_classification_complete=False,scope='Complete maximal parents for all nonalternating projective exact-distance2 rank2 length30 protocols. Every such protocol is a subspace of one listed maximal parent; descending unions and output/width classification remain required. The alternating sector is strictly dominated by shorter unit witnesses, independently of earlier inventory completeness.')
out=D2/'data/rank2-maximal-seeds30.json';assert not out.exists();out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(count,len(groups),len(selected))
