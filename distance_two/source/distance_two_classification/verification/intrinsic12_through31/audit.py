"""Independent streaming audit of the complete intrinsic-12 sector through 31.

Normal-form uniqueness and finite-bucket separation use the pinned, separately
reviewed algebraic certificates. Every published representative, SQL link,
occurrence aggregate and explicit map is checked afresh here.
"""
import collections,hashlib,itertools,json,pathlib,sqlite3,struct,subprocess,sys,time
HERE=pathlib.Path(__file__).resolve().parent
D=HERE.parents[1]
sys.path.insert(0,str(D/'baseline/indexed_domain'))
from json_stream import object_events
PINS={
 'results/unit30-q12-v1/unit12-pareto-task.json':'f5bf8f5d211e717d2f17c84b2a37de6f0aebd3d283b5cc6063b8a8723267f86b',
 'results/unit30-q12-v1/identity.json':'30e73d6123923f6b8fb45b81407c3932de5efb6f18b3b13f7166d44a745e64bc',
 'verification/unit30_output/full12-normalization-audit/audit.json':'ac86cf3f612bc0fa71d89698cce705d9ced4f5231a82e6c9070358d05a3dbf90',
 'verification/unit30_output/registry12-reuse.json':'3709bb5e01ad456f0d5db1d1b6d76f7a94ad08a9c5e471486df2c49e59ea41ca',
 'verification/unit30_output/fallback12-equivalence-complete.json':'e0bd4638599103358cd86cdd4aee5125070df9261af5eac99b3c45351d58cf26',
 'results/rank2-intrinsic12-v1/certification-source-closed.json':'a3c8a7664a5129b0c9641b51e1037f9df2d47b6c11ae6afdf1830990bd894c13',
 'verification/rank2_gluing/intrinsic12-independent-math-audit.json':'b64e359527384b2acd1e501e4f0ef2f609d107ea72af37299488fbc2da3abfda',
}
def sha(p):
 h=hashlib.sha256()
 with pathlib.Path(p).open('rb')as f:
  for b in iter(lambda:f.read(4<<20),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def dump(p,v):pathlib.Path(p).write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def rank(rows):
 piv={}
 for x in rows:
  while x:
   b=x.bit_length()-1
   if b in piv:x^=piv[b]
   else:piv[b]=x;break
 return len(piv)
def combine(rows,x):
 out=0
 for i,r in enumerate(rows):
  if x>>i&1:out^=r
 return out
def inverse(rows):
 piv={}
 for i,x in enumerate(rows):
  c=1<<i
  while x:
   b=x.bit_length()-1
   if b in piv:y,z=piv[b];x^=y;c^=z
   else:piv[b]=(x,c);break
 assert len(piv)==12
 out=[]
 for i in range(12):
  x=1<<i;c=0
  while x:y,z=piv[x.bit_length()-1];x^=y;c^=z
  out.append(c)
 return out
TERMS=[t for c in range(12)for t in [(c,c,c),*[(a,a,c)for a in range(c)],*[(a,b,c)for a in range(c)for b in range(a+1,c)]]]
def pack(bits):return [sum(v<<j for j,v in enumerate(bits[i:i+64]))for i in range(0,len(bits),64)]
def physical_words(L):return pack([(L[a]&L[b]&L[c]).bit_count()%2 for a,b,c in TERMS])
def image(words,basis):
 assert len(words)==5 and words[-1]>>42==0 and len(basis)==rank(basis)==12 and all(0<x<4096 for x in basis)
 tab=[[0]*12 for _ in range(12)]
 for bit,t in enumerate(TERMS):
  if words[bit//64]>>(bit%64)&1:
   triples=set(itertools.permutations(t))
   if len(set(t))==2:
    a,c=sorted(set(t));triples.update(itertools.permutations((a,c,c)))
   for a,b,c in triples:tab[a][b]|=1<<c
 products={}
 for a,b,c in TERMS:
  if(a,b)not in products:
   v=0
   for i in range(12):
    if basis[a]>>i&1:
     for j in range(12):
      if basis[b]>>j&1:v^=tab[i][j]
   products[a,b]=v
 return pack([(products[a,b]&basis[c]).bit_count()%2 for a,b,c in TERMS])
def key(words):return b'\x0c'+struct.pack('>5Q',*words)
def prior_rows():
 out={}
 for kind,name,row in object_events(D/'results/frontier-through29.json'):
  if kind=='item'and name=='protocols'and row['intrinsic_k']==12:
   assert row['output_id']not in out;out[row['output_id']]=row
 return out
def main():
 started=time.monotonic();evidence={}
 def pin(name,expected):
  if name not in evidence:
   actual=sha(D/name);assert actual==expected,(name,actual,expected);evidence[name]=actual
  else:assert evidence[name]==expected
 for name,h in PINS.items():pin(name,h)
 pub=D/'results/unit30-q12-v1';receipt=read(pub/'unit12-pareto-task.json');identity=read(pub/'identity.json')
 assert receipt['task_complete_for_pareto']and receipt['alternating_only']and not receipt['full_isotropic_census_claimed']
 for name,h in receipt['evidence'].items():pin(name,h)
 for name,field in [('index.sqlite','index_sha256'),('width-certificate.json','width_certificate_sha256'),('bounded-stage.json','bounded_stage_sha256')]:pin('results/unit30-q12-v1/'+name,receipt[field])
 assert identity['classes_sha256']==receipt['class_file_sha256']and identity['index_sha256']==receipt['index_sha256']
 normpath=D/'verification/unit30_output/full12-normalization-audit/classes.sqlite';normal=read(D/'verification/unit30_output/full12-normalization-audit/audit.json');pin(str(normpath.relative_to(D)),normal['database_sha256'])
 assert normal['passed']and normal['complete_normalization_coverage']and not normal['missing_parts']
 reuse=read(D/'verification/unit30_output/registry12-reuse.json');eq=read(D/'verification/unit30_output/fallback12-equivalence-complete.json')
 assert reuse['passed']and eq['passed']and eq['complete_output_resolution']
 for obj,fields in [(reuse,('evidence','physical_parts')),(eq,('evidence','anchor_files'))]:
  for field in fields:
   for name,h in obj[field].items():pin(name,h)
 prior=prior_rows();assert len(prior)==2945 and set(prior)==set(reuse['records'])
 costs=collections.Counter((r['n'],r['N'],r['w'])for r in prior.values());assert costs=={(26,13,13):41,(28,13,13):2904}
 registry={};unbounded_prior=set()
 for oid,item in reuse['records'].items():
  assert prior[oid]['output_words']==item['record']['words']
  if item['bounded']:
   assert image(item['record']['words'],item['primary_to_normal_basis'])==item['normalized_words'];k=key(item['normalized_words']);assert k not in registry;registry[k]=item
  else:unbounded_prior.add(oid)
 assert len(registry)==2921 and len(unbounded_prior)==24
 fallback={};finite={};seen_old=set();fallback_maps=0
 for g in eq['groups']:
  assert g['graph_separator_words']is None
  old=[];physical=[]
  for member in g['members']:
   rec=member['record'];basis=member['basis_to_reference'];assert image(rec['words'],basis)==g['reference']['words'];fallback_maps+=1
   if rec['kind']=='physical':
    assert physical_words(rec['physical_rows'])==rec['words'];idx=rec['index'];assert idx not in fallback;fallback[idx]=rec;physical.append(member)
   else:
    assert rec['kind']=='prior'and rec['output_id']in unbounded_prior;assert prior[rec['output_id']]['output_words']==rec['words'];assert rec['output_id']not in seen_old;seen_old.add(rec['output_id']);old.append(member)
  assert len(old)<=1
  if not physical:continue
  rep=min(physical,key=lambda m:m['record']['index']);basis=rep['basis_to_reference'];words=g['reference']['words']
  if old:
   o=old[0];oid=o['record']['output_id'];words=o['record']['words'];basis=[combine(basis,v)for v in inverse(o['basis_to_reference'])];scheme='explicit-prior-output-basis-v1'
  else:oid='FQ12L31-'+g['class_label'];scheme='finite-alternating-sector-through31-explicit-basis-v1'
  idx=rep['record']['index'];assert idx not in finite;finite[idx]=dict(oid=oid,words=words,basis=basis,count=len(physical),prior=bool(old),key=b'F'+bytes.fromhex(g['class_label']),scheme=scheme)
 assert len(eq['groups'])==156 and len(fallback)==1078 and len(finite)==153 and seen_old==unbounded_prior and fallback_maps==1102
 short=read(D/'verification/unit30_output/degenerate12-shortening.json');degenerate={int(i)for i in short['witnesses']};assert len(degenerate)==2253 and not(degenerate&fallback.keys())
 db=sqlite3.connect('file:'+str(pub/'index.sqlite')+'?mode=ro',uri=True);db.execute('PRAGMA cache_size=-32768');db.execute('ATTACH DATABASE ? AS norm',(str(normpath),));db.execute('PRAGMA norm.cache_size=-32768')
 assert db.execute('SELECT count(*),min(k),max(k),min(q),max(q),sum(bounded) FROM norm.physical').fetchone()==(3852572,12,12,12,12,3851494)
 unsupported={r[0]for r in db.execute('SELECT idx FROM norm.physical WHERE bounded=0')};assert unsupported==fallback.keys()
 aggregates=db.execute('SELECT key,min(idx),count(*) FROM norm.physical WHERE bounded=1 GROUP BY key')
 reps=db.execute('SELECT key,idx,occurrences FROM representatives ORDER BY key');count=mass=0
 for a,b in itertools.zip_longest(aggregates,reps):assert a==b;count+=1;mass+=a[2]
 assert(count,mass)==(2901133,3851494)
 print(json.dumps(dict(stage='aggregate_and_finite_maps_pass',bounded_classes=count,finite_maps=fallback_maps)),flush=True)
 # One pass through physical raw records verifies exhaustive normalization index
 # coverage as well as every selected representative. No per-record SQL lookup.
 rawpath=D/'results/perlmutter/projective-unit30-ranges-4baaa3efff5019db/q12-raw.jsonl';raw=rawpath.open('rb');rawhash=hashlib.sha256();rawidx=-1;rawrow=None;footer=None;saved={}
 normidx=iter(db.execute('SELECT idx FROM norm.physical WHERE k=12 ORDER BY idx'));next_norm=next(normidx,None)
 def advance(target):
  nonlocal rawidx,rawrow,next_norm,footer
  while rawidx<target:
   line=raw.readline();assert line;rawidx+=1;rawhash.update(line);rawrow=json.loads(line)
   if rawidx==3854825:footer=rawrow;continue
   assert rawrow['kind']=='raw_candidate'and rawrow['n']==30 and rawrow['r']==1 and rawrow['k']==12 and rawrow['check_rows']==[1073741823]
   if rawidx in degenerate:assert rawrow['intrinsic_k']<12
   else:assert rawrow['intrinsic_k']==12 and next_norm==(rawidx,);next_norm=next(normidx,None)
   if rawidx in fallback:assert rawrow['logical_rows']==fallback[rawidx]['physical_rows'];saved[rawidx]=rawrow
  return rawrow
 query='''SELECT c.output_id,c.class_key,c.representative_idx,c.occurrences,c.dominated,c.offset,c.bytes,
 r.key,r.idx,r.occurrences,p.basis FROM classes c LEFT JOIN representatives r ON c.class_key=r.key
 LEFT JOIN norm.physical p ON p.k=12 AND p.idx=c.representative_idx ORDER BY c.rowid'''
 rows=db.execute(query);classes_hash=hashlib.sha256();payload_hash=hashlib.sha256();batch=bytearray();counts=collections.Counter();seen_prior=set();offset=0;previous=-1;finite_started=False
 native=HERE/'physical';native_inputs=0
 def verify_batch():
  nonlocal native_inputs
  if not batch:return
  payload_hash.update(batch);r=subprocess.run([str(native)],input=batch,capture_output=True,timeout=120,check=True);number=len(batch)//240;assert r.stdout==f'{number}\n'.encode();native_inputs+=number;batch.clear()
 with (pub/'classes.jsonl').open('rb')as stream:
  for row,line in itertools.zip_longest(rows,stream):
   assert row is not None and line is not None;classes_hash.update(line);v=json.loads(line)
   oid,k,idx,occ,dom,off,size,rkey,ridx,rocc,encoded_basis=row
   assert off==offset and size==len(line);offset+=size
   assert(oid,idx,occ,bool(dom))==(v['output_id'],v['representative_raw_index'],v['physical_occurrences'],v['dominated_by_prior_n28'])
   if k[:1]==b'\x0c':
    assert not finite_started and idx>previous;previous=idx;assert(k,idx,occ)==(rkey,ridx,rocc)
    physical=advance(idx);basis=json.loads(encoded_basis);words=list(struct.unpack('>5Q',k[1:]));old=registry.get(k)
    if old:
     assert oid==old['record']['output_id'];basis=[combine(basis,x)for x in inverse(old['primary_to_normal_basis'])];words=old['record']['words'];scheme='explicit-prior-output-basis-v1'
    else:assert oid=='NQ12_'+''.join(f'{x:016x}'for x in words);scheme='intrinsic-spanning-graph-1024-v1'
    assert bool(dom)==bool(old)
   else:
    if not finite_started:advance(3854825);finite_started=True;previous=-1
    assert idx>previous;previous=idx;f=finite[idx];assert(oid,k,occ,bool(dom))==(f['oid'],f['key'],f['count'],f['prior']);basis,words,scheme=f['basis'],f['words'],f['scheme'];physical=saved[idx]
   assert v['basis_in_logical_rows']==basis and v['output_words']==words and v['canonicalization']==scheme
   for field,value in physical.items():assert v[field]==('output_class'if field=='kind'else value),(idx,field)
   assert(v['N'],v['w'],v['intrinsic_k'],v['d_Z'],v['error_coefficient'])==(13,13,12,2,435)
   batch.extend(struct.pack('<30Q',idx,*v['logical_rows'],*basis,*words))
   counts['classes']+=1;counts['physical']+=occ;counts['prior'if dom else'new']+=1
   if dom:assert oid in prior and oid not in seen_prior;seen_prior.add(oid)
   if counts['classes']%10000==0:verify_batch()
   if counts['classes']%250000==0:print(json.dumps(dict(stage='class_replay',**counts)),flush=True)
 verify_batch();advance(3854825);assert not raw.read(1);raw.close();assert next_norm is None
 assert rawhash.hexdigest()==receipt['raw_sha256']and footer==receipt['projective_census']
 assert classes_hash.hexdigest()==receipt['class_file_sha256']and native_inputs==2901286
 assert counts==dict(classes=2901286,physical=3852572,prior=2732,new=2898554)
 assert len(prior.keys()-seen_prior)==213
 evidence[str(rawpath.relative_to(D))]=rawhash.hexdigest();evidence['results/unit30-q12-v1/classes.jsonl']=classes_hash.hexdigest()
 noncert=read(D/'results/rank2-intrinsic12-v1/certification-source-closed.json');assert noncert['status']=='PASS'and noncert['complete_for_pareto_in_stated_sector']
 for field in('evidence','source_sha256'):
  for name,h in noncert[field].items():pin(name,h)
 nf='results/rank2-intrinsic12-v1/frontier.json';pin(nf,noncert['frontier_sha256']);nonalt=read(D/nf)['protocols'];assert len(nonalt)==99
 assert len({r['output_id']for r in nonalt})==99
 for r in nonalt:
  assert(r['n'],r['N'],r['w'],r['intrinsic_k'])==(30,14,13,12)
  assert r['output_id']not in prior and not db.execute('SELECT 1 FROM classes WHERE output_id=?',(r['output_id'],)).fetchone()
 db.close()
 source={str(p.relative_to(D)):sha(p)for p in[HERE/'audit.py',HERE/'physical.cpp',HERE/'physical',D/'baseline/indexed_domain/json_stream.py']}
 report=dict(schema='d2-intrinsic12-through31-independent-audit-v1',status='PASS',complete_for_pareto_in_stated_sector=True,exact_distance=2,intrinsic_dimension=12,maximum_length=31,
  alternating_counts=dict(counts),prior_classes=2945,prior_classes_absent_at30=213,prior_costs=[dict(n=n,N=N,w=w,classes=c)for(n,N,w),c in sorted(costs.items())],nonalternating_classes=99,combined_classes=2901598,
  finite_explicit_maps_replayed=1102,prior_normalization_maps_replayed=2921,physical_representatives_independently_replayed=native_inputs,physical_replay_payload_sha256=payload_hash.hexdigest(),
  finite_scope='FQ12L31 names identify alternating intrinsic12 classes only through length31; larger scopes require explicit extension or aliases.',
  trust_boundary='Normal-form completeness/uniqueness, kernel-bucket separation and raw ancestry are the pinned reviewed certificates. SQL aggregates, all row/index/raw links, all explicit published physical maps and all finite equivalences are independently replayed here. Shared unit width13 follows full rank and self-orthogonality; the separate nonalternating certificate replays all99 literal optimal schedules.',
  evidence=evidence,source_sha256=source,elapsed_seconds=time.monotonic()-started)
 dump(HERE/'audit.json',report);print(json.dumps(dict(status='PASS',combined_classes=2901598,seconds=report['elapsed_seconds'])),flush=True)
if __name__=='__main__':main()
