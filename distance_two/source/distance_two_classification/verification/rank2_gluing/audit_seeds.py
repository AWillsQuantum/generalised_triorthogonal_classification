"""Recursive seed/catalogue admission using independent binary algebra and mass checks."""
import hashlib,json
from itertools import combinations_with_replacement
from math import factorial,prod,comb
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
PINS={'rank2-gluing-n28-t1-v2':'75581b99733a6f4a6c2676a6d27cbe0c56e096a2b71b3e1b93429593885a37a9','rank2-gluing-n30-t1':'eed1ddae9c237046e8ef60e972c2cbeccccf75a62944990abac3b13b5e082a29','rank2-gluing-n28-t2-six-v2':'06715316c0912ad58581976fd28eb6b179a27ef56646fdb675742e1b27411c46','rank2-gluing-n30-t2-six':'213a7b2da0876c3795273e1a5a6d80c77ce1e7221703cdad113b79a2ac8ee359'}
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def rank(rows):
 piv={}
 for x in rows:
  while x:
   b=x.bit_length()-1
   if b not in piv:piv[b]=x;break
   x^=piv[b]
 return len(piv)
def words(rows):
 values=[0]
 for r in rows:values +=[x^r for x in values]
 return values
def pairing(a,b):return(a&b).bit_count()%2
def mass(n,k):
 a=prod(2**(n-2-i)-2**i for i in range(k));b=prod(2**k-2**i for i in range(k));assert a%b==0;return a//b
def intrinsic(L):
 pairs=[a&b for a,b in combinations_with_replacement(L,2)];return rank(sum(pairing(r,p)<<i for i,p in enumerate(pairs))for r in L)
evidence={};catalogue_reports={}
for t in(1,2):
 root=D2/f'data/rank2-blocks-t{t}';pub=read(root/'publication.json');assert pub['status']=='PASS'
 evidence[str((root/'publication.json').relative_to(D2))]=sha(root/'publication.json')
 assert all(sha(D2/name)==digest for name,digest in pub['source_sha256'].items());assert sha(D2/'results/saturated-n30/small-catalogues.json')==pub['source_catalogue_sha256']
 for name,digest in pub['files'].items():assert sha(root/name)==digest
 levels=[]
 for summary in pub['levels']:
  n=summary['n'];codim=summary['t'];entry=read(root/f'n{n:02}-t{codim:02}.json');d=n//2-codim;k=d-1;unit=2**n-1
  if k:
   native=read(root/f'n{n:02}-t{codim:02}-native.json');records=native['records'];assert native['inputs']['worker_sha256']==pub['native_sha256'] and native['footer']['distinct']==len(records) and native['footer']['support_order']==factorial(n)
   assert len({tuple(r['key'])for r in records})==len(records)
  else:records=[dict(logical_rows=[],orbit_size=1,automorphism_order=factorial(n))]
  assert len(records)==entry['complete_classes'] and sum(r['orbit_size']for r in records)==entry['complete_labelled_mass']==mass(n,k)
  physical={}
  for r in records:
   D=[unit,*r['logical_rows']];assert rank(D)==d and all(pairing(a,b)==0 for a in D for b in D)
   assert r['automorphism_order']*r['orbit_size']==factorial(n)
   W=words(D);assert len(set(W))==2**d
   if min(x.bit_count()for x in W if x)>=4:physical[tuple(sorted(W))]=r
  assert len(physical)==entry['minimum_weight4_classes']==len(entry['codes'])
  assert sum(v['orbit_size']for v in physical.values())==entry['minimum_weight4_labelled_mass']
  for c in entry['codes']:
   D=c['rows'];Q=c['quotient_basis'];W=words(D);assert unit in W and rank(D)==d and min(x.bit_count()for x in W if x)>=4
   assert tuple(sorted(W))in physical and physical[tuple(sorted(W))]['automorphism_order']==c['automorphism_order'] and c['labelled_orbit_size']==factorial(n)//c['automorphism_order']
   assert len(Q)==2*codim and rank(D+Q)==d+2*codim and all(pairing(a,b)==0 for a in D for b in Q)
   assert all(pairing(a,b)==int(i//2==j//2 and i!=j)for i,a in enumerate(Q)for j,b in enumerate(Q))
  levels.append(dict(n=n,t=codim,complete_classes=len(records),selected_classes=len(physical)))
 catalogue_reports[str(t)]=levels
reports=[]
for folder,pin in PINS.items():
 root=D2/'results'/folder;path=root/'publication.json';assert sha(path)==pin;pub=read(path);assert pub['status']=='PASS'
 assert all(sha(D2/name)==digest for name,digest in pub['source_sha256'].items())
 t=1 if't1'in folder else 2;n=pub['n'];planpath=D2/f'baseline/rank2_gluing/plans/n{n}-t{t}{"-six"if t==2 else""}.json';plan=read(planpath);assert sha(planpath)==pub['plan_sha256']
 assert all(sha(D2/name)==digest for name,digest in plan['source_sha256'].items());groups={g['task']['check_space_id']:g for g in plan['groups']};assert set(groups)==set(pub['proofs'])
 blocks=D2/f'data/rank2-blocks-t{t}';assert sha(blocks/'publication.json')==pub['block_publication_sha256'];count=0
 for h,digest in pub['proofs'].items():
  p=root/h/'proof.json';assert sha(p)==digest;v=read(p);task=v['task'];H=task['check_rows'];fibres=v['fibres'];sizes=list(map(len,fibres));assert v['task']==groups[h]['task'] and fibres==groups[h]['fibres']
  assert v['t']==t and task['n']==n and task['k']==n//2-t-2 and rank(H)==2
  assert sorted(sum(fibres,[]))==list(range(n)) and len(fibres)==3
  labels=[{sum((r>>j&1)<<i for i,r in enumerate(H))for j in F}for F in fibres];assert all(len(x)==1 for x in labels) and set.union(*labels)=={1,2,3}
  assert all(m%2==0 for m in sizes)
  total=1
  for m in sizes:
   if m<2*t+2:total=0;continue
   file=blocks/f'n{m:02}-t{t:02}.json'
   if min(sizes)<2*t+2 and not file.exists():total=0;continue
   b=read(file);total*=b['minimum_weight4_labelled_mass']
  sp=6 if t==1 else 720;total*=sp*sp
  support=prod(factorial(m)for m in sizes)*prod(factorial(sizes.count(m))for m in set(sizes));assert support==v['support_order'] and total==v['exact_labelled_seed_mass']
  assert sum(r['orbit_size']for r in v['orbits'])==total and len({tuple(r['key'])for r in v['orbits']})==v['representatives']==len(v['raw_candidates'])
  for r,raw in zip(v['orbits'],v['raw_candidates'],strict=True):
   L=r['logical_rows'];F=H+L;assert rank(F)==len(F)==n//2-t and len(L)==task['k']
   assert all((a&b&hrow).bit_count()%2==0 for hrow in H for a in F for b in F)
   assert len({sum((a>>j&1)<<i for i,a in enumerate(F))for j in range(n)})==n
   assert rank(sum(pairing(a,b)<<i for i,b in enumerate(L))for a in L)==2*t
   assert intrinsic(L)==raw['intrinsic_k']>0 and r['automorphism_order']*r['orbit_size']==support
   assert raw['logical_rows']==L and raw['check_rows']==H and raw['orbit_size']==r['orbit_size'] and raw['d_Z']==2 and raw['error_coefficient']==sum(comb(m,2)for m in sizes)
  count+=v['representatives']
 reports.append(dict(publication=str(path.relative_to(D2)),publication_sha256=pin,n=n,t=t,groups=len(groups),seeds=count))
assert sum(v['seeds']for v in reports)==455
out=D2/'verification/rank2_gluing/seed-admission-audit.json';assert not out.exists();out.write_text(json.dumps(dict(status='PASS',producer_sha256=sha(Path(__file__)),seed_publications=reports,block_levels=catalogue_reports,evidence=evidence,physical_seeds=455,scope='Independent physical algebra, exact quotient pairings, full block orbit masses and maximal seed labelled masses. Native canonical keys and exact automorphism orders rely on the separately reviewed immutable marked-code worker; full n28 ascending controls independently match its maximal and downward sets.'),indent=2)+'\n');print(reports)
