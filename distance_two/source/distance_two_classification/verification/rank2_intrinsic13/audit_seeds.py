"""Independent every-seed physical/full-word/Aut/mass/optimal-width audit at n32."""
import hashlib,json,math,os,pathlib,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rank(rows):
 pivots={}
 for x in rows:
  while x:
   bit=(x&-x).bit_length()-1
   if bit not in pivots:pivots[bit]=x;break
   x^=pivots[bit]
 return len(pivots)
def intrinsic(rows):
 slots=[(a,b)for a in rows for b in rows] # Deliberately includes both orders and repeated slots.
 return rank(sum(((x&a&b).bit_count()%2)<<i for i,(a,b)in enumerate(slots))for x in rows)
def width(n,checks,rows,fibres):
 N=len(rows)+len(checks);universe=2**n-1;full=checks+rows;chosen=None
 for fibre in fibres:
  mask=sum(1<<j for j in fibre)
  if rank(x&(universe^mask)for x in full)<N:chosen=fibre;break
 assert chosen is not None
 order=[j for j in range(n)if j not in chosen]+chosen;prefix=0;peak=0
 for j in order:
  suffix=universe^prefix;prefix|=1<<j
  peak=max(peak,rank(x&prefix for x in full)+rank(x&suffix for x in checks)-2)
 assert peak==N-1
 return dict(N=N,w=peak,order_1based=[j+1 for j in order])
def main():
 source=D/'results/rank2-intrinsic13-seeds32';publication=read(source/'publication.json');planpath=D/'baseline/rank2_intrinsic13/plan32.json';plan=read(planpath)
 blocks=D/'data/rank2-blocks-t1-through24';blockpub=read(blocks/'publication.json');blockaudit=H/'block-audit.json';assert read(blockaudit)['status']=='PASS'and read(blockaudit)['block_publication_sha256']==sha(blocks/'publication.json')
 assert publication['status']=='PASS'and publication['n']==32 and publication['groups']==len(plan['groups'])==19 and publication['plan_sha256']==sha(planpath)
 for name,digest in publication['source_sha256'].items():assert sha(D/name)==digest
 all_flags=[];reports=[];physical=[]
 for group in plan['groups']:
  task=group['task'];proofpath=source/task['check_space_id']/'proof.json';assert sha(proofpath)==publication['proofs'][task['check_space_id']];p=read(proofpath)
  assert p['task']==task and p['fibres']==group['fibres']and p['t']==1 and p['common_bilinear_rank']==2 and p['physical_rank']==15 and p['plan_sha256']==sha(planpath)
  sizes=list(map(len,group['fibres']));counts={s:sizes.count(s)for s in sizes};support=math.prod(math.factorial(s)for s in sizes)*math.prod(math.factorial(c)for c in counts.values());expected=36
  for s in sizes:
   if s<4:assert s==2;expected=0;continue
   path=blocks/f'n{s:02}-t01.json';assert sha(path)==blockpub['files'][path.name]and p['block_catalogue_files'][path.name]==sha(path);expected*=read(path)['minimum_weight4_labelled_mass']
  assert p['support_order']==support and p['exact_labelled_seed_mass']==expected and p['representatives']==len(p['orbits'])==len(p['raw_candidates'])
  first=len(all_flags)
  for ordinal,(orbit,raw)in enumerate(zip(p['orbits'],p['raw_candidates'],strict=True)):
   checks=task['check_rows'];rows=orbit['logical_rows'];full=checks+rows
   assert len(rows)==13 and rank(full)==15 and all(type(x)is int and 0<x<2**32 for x in full)
   assert all((h&a&b).bit_count()%2==0 for h in checks for a in full for b in full)
   syndromes=[sum((h>>j&1)<<i for i,h in enumerate(checks))for j in range(32)];assert min(syndromes)>0
   assert len({sum((h>>j&1)<<i for i,h in enumerate(full))for j in range(32)})==32
   assert rank(sum(((x&y).bit_count()%2)<<j for j,y in enumerate(rows))for x in rows)==2
   q=intrinsic(rows);assert raw['logical_rows']==rows and raw['intrinsic_k']==q and raw['check_rows']==checks and raw['d_Z']==2 and raw['error_coefficient']==sum(s*(s-1)//2 for s in sizes)
   assert orbit['automorphism_order']*orbit['orbit_size']==support and raw['orbit_size']==orbit['orbit_size']
   schedule=width(32,checks,rows,group['fibres']);assert schedule['w']==14
   physical.append(dict(task_index=task['index'],check_space_id=task['check_space_id'],orbit_ordinal=ordinal,check_rows=checks,logical_rows=rows,intrinsic_k=q,automorphism_order=orbit['automorphism_order'],orbit_size=orbit['orbit_size'],schedule=schedule))
   all_flags.append((32,checks,rows))
  reports.append(dict(check_space_id=task['check_space_id'],task_index=task['index'],first=first,count=len(p['orbits']),support_order=support,expected_mass=expected,proof_sha256=sha(proofpath)))
 worker=D/'verification/selfdual_descent/full-flag-keys';assert sha(worker)=='90229269897d748b8304f7d6563eb3ee578f9523d1ea5e65f6ee9fe72fbdb2c5'
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs');keys=[];cache=H/'seed-full-keys';cache.mkdir(exist_ok=True)
 for first in range(0,len(all_flags),32):
  flags=all_flags[first:first+32];payload=''.join(' '.join(map(str,[n,len(h),len(l),*h,*l]))+'\n'for n,h,l in flags);identity=dict(payload_sha256=hashlib.sha256(payload.encode()).hexdigest(),worker_sha256=sha(worker),first=first,count=len(flags));path=cache/f'{first:06}.json'
  if path.exists():value=read(path);assert value['inputs']==identity
  else:
   start=time.monotonic();run=subprocess.run([str(worker)],input=payload,text=True,capture_output=True,check=True,env=env,timeout=180);out=[json.loads(x)for x in run.stdout.splitlines()];assert len(out)==len(flags);value=dict(inputs=identity,records=out,seconds=time.monotonic()-start);path.write_text(json.dumps(value,indent=2)+'\n')
  keys.extend(value['records']);print('full-word checked',first+len(flags),'/',len(all_flags),flush=True)
 assert len(keys)==len(all_flags)and len({tuple(k['key_words'])for k in keys})==len(keys)
 for i,(row,key)in enumerate(zip(physical,keys,strict=True)):
  assert row['automorphism_order']==key['automorphism_group_order'];row['independent_full_word_key']=key['key_words']
 for report in reports:
  selected=physical[report['first']:report['first']+report['count']];assert sum(report['support_order']//r['automorphism_order']for r in selected)==report['expected_mass']
 target=H/'physical-seeds.json';assert not target.exists();target.write_text(json.dumps(physical,indent=2)+'\n')
 result=dict(schema='d2-rank2-intrinsic13-independent-seed-audit-v1',status='PASS',n=32,physical_k=13,check_rank=2,common_bilinear_rank=2,source_sha256=sha(pathlib.Path(__file__)),plan_sha256=sha(planpath),seed_publication_sha256=sha(source/'publication.json'),block_audit_sha256=sha(blockaudit),block_publication_sha256=sha(blocks/'publication.json'),full_word_worker_sha256=sha(worker),full_word_build_sha256=sha(worker.with_suffix('.build.json')),representatives=len(physical),intrinsic_counts={str(q):sum(r['intrinsic_k']==q for r in physical)for q in sorted({r['intrinsic_k']for r in physical})},groups=reports,full_key_files={p.name:sha(p)for p in sorted(cache.glob('*.json'))},physical_seeds_sha256=sha(target),width_theorem_review_sha256=sha(D/'verification/rank2_gluing/width-exact-independent-math-review.json'),scope='All projective maximal common-rank-two seed flags at n32,k13,r2; intrinsic13 subset is retained for the new nonalternating sector. Lower intrinsic ranks are recorded but not classified here.')
 output=H/'seed-audit.json';assert not output.exists();output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='PASS',representatives=len(physical),intrinsic_counts=result['intrinsic_counts'])))
if __name__=='__main__':main()
