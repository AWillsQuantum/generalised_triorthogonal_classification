"""Pinned cumulative exact-d2 nonalternating output sector through input length30.

Every distinct admitted (output,n,N,w) cost has one unchanged physical witness.
Only componentwise strict Pareto dominance is used across ranks and lengths.
"""
import collections,csv,gzip,hashlib,json,pathlib,sqlite3,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import Parser
sys.path.insert(0,str(D/'verification/rank2_gluing'));from audit_aliases import image
PINS={
 'results/frontier-through29.json':'dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55',
 'results/through29-certification.json':'c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d',
 'results/n30-ranks3-through8-coverage.json':'39a20b6f435ef9d6a9ccf5d67f43e973bc5e1e627796c868309478cb1bcd255d',
 'results/rank2-n30-v1/certification.json':'a013e979cfba5f02652cdc66a8bfaedb5a0fe570e399394a39b3f36ab0a5b4a8',
 'results/rank2-original-n30-aliases/aliases.json':'70fabc4c9cb4bbbe410a1a2f5b784c76ffcacd85bd433c8912f877b5650818a4',
 'verification/rank2_gluing/original-n30-alias-independent-audit.json':'63236447604faad3df53450abeb4945a2e878f209cb8382d4ade4d880826638f',
 'results/verified-named-nonalternating-28-29-31-33.json.gz':'a92c141bb119f3cf08178b0de006a241d82d4052be9343f05e4b6eaf3522533e',
}
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(x):return json.dumps(x,sort_keys=True,separators=(',',':'))
def read(p):
 with (gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:return json.load(f)
def protocols(p):
 with (gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:
  s=Parser(f);s.expect('{');seen=set();found=False
  while s.peek()!='}':
   key=s.value();assert isinstance(key,str)and key not in seen;seen.add(key);s.expect(':')
   if key=='protocols':
    found=True;yield from s.array()
   else:s.value()
   if s.peek()=='}':break
   s.expect(',');assert s.peek()!='}'
  s.expect('}');s.end();assert found
def sector(q,words):
 total=q+q*(q-1)//2+q*(q-1)*(q-2)//6
 assert len(words)==(total+63)//64 and all(type(w)is int and 0<=w<1<<64 for w in words)and words[-1]>>(total%64 or 64)==0
 bit=0;diagonal=False;pair=False
 for c in range(q):
  diagonal|=bool(words[bit//64]>>(bit%64)&1);bit+=1
  for a in range(c):pair|=bool(words[bit//64]>>(bit%64)&1);bit+=1
  bit+=c*(c-1)//2
 assert bit==total
 return diagonal,pair
def original_words(oid):
 prefix,text=oid.split('_');assert prefix.startswith(('Q','GQ'))and len(text)%16==0
 return[int(text[i:i+16],16)for i in range(0,len(text),16)]
def source_files():return[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py',D/'verification/rank2_gluing/audit_aliases.py']
def main():
 out=pathlib.Path(sys.argv[1]).resolve();assert __debug__ and not out.exists();out.mkdir(parents=True);evidence={}
 def pin(name,h=None):
  p=D/name;actual=sha(p);assert actual==(h or PINS[name]);evidence[name]=actual;return p
 for name,h in PINS.items():pin(name,h)
 prior=read(D/'results/through29-certification.json');assert prior['status']=='PASS'and prior['complete_within_scope']and prior['maximum_input_length']==29
 coverage=read(D/'results/n30-ranks3-through8-coverage.json');assert coverage['status']=='PASS'and coverage['complete_within_stated_scope']and coverage['scope']['retained_tasks']==7256
 r2=read(D/'results/rank2-n30-v1/certification.json');assert r2['status']=='PASS'and r2['complete_retained_rank2_tasks']and r2['retained_tasks']==153
 rank2path=pin('results/rank2-n30-v1/frontier.json.gz',r2['files']['frontier.json.gz'])
 pin('verification/rank2_gluing/frontier-complete-independent-audit.json',r2['independent_frontier_audit_sha256'])
 for name,h in coverage['evidence'].items():pin(name,h)
 aliases=read(D/'results/rank2-original-n30-aliases/aliases.json');named=read(D/'results/verified-named-nonalternating-28-29-31-33.json.gz');assert aliases['status']==named['status']=='PASS'
 # The broad named dictionary supplies identities only. Its >30 costs are never
 # admitted; all cost rows below come exclusively from the three <=30 sources.
 byid={};bytag={};unsupported=set(named['unbounded'])|set(aliases['unsupported_original_ids']);replayed=0
 def identity(oid,q,words,normal,basis):
  nonlocal replayed
  assert original_words(oid)==words and image(q,words,basis)==normal;replayed+=1
  tag=str(q)+'_'+''.join(f'{x:016x}'for x in normal)
  if oid in byid:assert byid[oid]==(q,words,tag)
  if tag in bytag:assert bytag[tag]==oid
  byid[oid]=(q,words,tag);bytag[tag]=oid
 for tag,v in named['bounded'].items():
  q,text=tag.split('_');normal=[int(text[i:i+16],16)for i in range(0,len(text),16)]
  identity(v['output_id'],int(q),original_words(v['output_id']),normal,v['basis'])
 for oid,v in aliases['records'].items():
  if v['bounded']:identity(oid,v['q'],v['words'],v['normalized_words'],v['primary_to_normal_basis'])
  else:assert oid in unsupported and original_words(oid)==v['words']
 db=sqlite3.connect(out/'costs.sqlite');db.execute('PRAGMA journal_mode=DELETE');db.execute('PRAGMA synchronous=FULL')
 db.executescript('CREATE TABLE classes(oid TEXT PRIMARY KEY,q INTEGER,words TEXT,normalized_key TEXT,diagonal INTEGER); CREATE TABLE costs(oid TEXT,input_n INTEGER,space_N INTEGER,w INTEGER,body TEXT,source TEXT,source_index INTEGER,occurrences INTEGER,PRIMARY KEY(oid,input_n,space_N,w)); CREATE TABLE frontier(oid TEXT,input_n INTEGER,space_N INTEGER,w INTEGER,PRIMARY KEY(oid,input_n,space_N,w));')
 cache={};counts=collections.Counter();categories=collections.defaultdict(collections.Counter)
 def admit(row,name,index,group):
  q=row['intrinsic_k'];words=row['output_words'];oid=row['output_id'];n,N,w=(row[x]for x in('n','N','w'));assert 1<=n<=30 and row['d_Z']==2 and N==row['k']+row['r']and q<=row['k']and q+1<=w<=N
  diagonal,pair=sector(q,words);categories[group]['all_rows']+=1
  if not(diagonal or pair):categories[group]['alternating_rows']+=1;return
  categories[group]['nonalternating_rows']+=1;key=None
  if group=='rank2':
   assert row['r']==2 and n==30 and not diagonal and pair
   if 'normalized_key'in row:
    b=bytes.fromhex(row['normalized_key']);assert b[0]==q and (len(b)-1)%8==0;key=str(q)+'_'+b[1:].hex()
    if oid.startswith('NQ'):
     assert oid=='NQ'+key and words==[int.from_bytes(b[i:i+8],'big')for i in range(1,len(b),8)]and key not in bytag
    else:assert oid in byid and byid[oid]==(q,words,key)
   else:assert oid.startswith('GQ11_')and q==11 and original_words(oid)==words
  else:
   assert original_words(oid)==words
   if not diagonal:
    if oid in byid:assert byid[oid][:2]==(q,words);key=byid[oid][2]
    else:assert oid in unsupported
  value=(q,words,key,int(diagonal))
  if oid in cache:assert cache[oid]==value
  else:cache[oid]=value;db.execute('INSERT INTO classes VALUES(?,?,?,?,?)',(oid,q,packed(words),key,int(diagonal)))
  db.execute('INSERT INTO costs VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(oid,input_n,space_N,w) DO UPDATE SET occurrences=occurrences+1',(oid,n,N,w,packed(row),name,index));counts['admitted_rows']+=1
 for i,row in enumerate(protocols(D/'results/frontier-through29.json')):admit(row,'results/frontier-through29.json',i,'prior')
 db.commit();assert categories['prior']['all_rows']==prior['protocols'];print(packed(dict(stage='prior',counts=categories['prior'])),flush=True)
 tasks=collections.Counter()
 for idx,info in sorted(coverage['task_coverage'].items(),key=lambda x:int(x[0])):
  tasks[info['kind']]+=1
  if info['kind']=='constructive_strict_pareto_dominance':continue
  assert info['kind']in('explicit_tensor_and_optimal_width','original_canonicalization_and_optimal_width')
  path=pin(info['receipt'],info['sha256']);receipt=read(path);assert len(receipt['candidates'])==info['candidates']
  for i,row in enumerate(receipt['candidates']):
   assert row['n']==30 and row['r']>=3;admit(row,info['receipt'],i,'ranks3plus')
  if sum(tasks.values())%500==0:db.commit();print(packed(dict(stage='ranks3plus',tasks=sum(tasks.values()))),flush=True)
 assert categories['ranks3plus']['all_rows']==coverage['scope']['resolved_candidates']==232430
 assert sum(tasks.values())==7256 and tasks['explicit_tensor_and_optimal_width']+tasks['original_canonicalization_and_optimal_width']==7254
 for i,row in enumerate(protocols(rank2path)):admit(row,'results/rank2-n30-v1/frontier.json.gz',i,'rank2')
 assert categories['rank2']['all_rows']==176668;db.commit()
 # Compare every admitted triple against every other triple of its output.
 # This keeps N/w trade-offs even where the check ranks differ.
 db.execute('INSERT INTO frontier SELECT a.oid,a.input_n,a.space_N,a.w FROM costs a WHERE NOT EXISTS(SELECT 1 FROM costs b WHERE b.oid=a.oid AND b.input_n<=a.input_n AND b.space_N<=a.space_N AND b.w<=a.w AND(b.input_n<a.input_n OR b.space_N<a.space_N OR b.w<a.w))');db.commit()
 assert db.execute('SELECT count(*) FROM classes').fetchone()[0]==len(cache)
 diagonal_set=set(db.execute('SELECT f.oid,f.input_n,f.space_N,f.w FROM frontier f JOIN classes c USING(oid) WHERE c.diagonal=1'))
 diagonal_cert_path=D/'results/nonzero-diagonal-through31/certificate.json';dc=read(diagonal_cert_path);assert dc['status']=='PASS'and dc['complete_within_scope'];pin(str(diagonal_cert_path.relative_to(D)),sha(diagonal_cert_path));diagonal_path=pin('results/nonzero-diagonal-through31/frontier.json.gz',dc['frontier_sha256'])
 expected_diagonal={(r['output_id'],r['n'],r['N'],r['w'])for r in protocols(diagonal_path)if r['n']<=30};assert diagonal_set==expected_diagonal and len(diagonal_set)==4782
 files={};cost_count=db.execute('SELECT count(*) FROM costs').fetchone()[0];frontier_count=db.execute('SELECT count(*) FROM frontier').fetchone()[0];frontier_classes=db.execute('SELECT count(DISTINCT oid)FROM frontier').fetchone()[0]
 with (out/'attained-costs.jsonl.gz').open('wb')as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=1)as f:
  for oid,n,N,w,body,source,index,occ in db.execute('SELECT * FROM costs ORDER BY oid,input_n,space_N,w'):
   f.write((packed(dict(protocol=json.loads(body),source=source,source_index=index,occurrences=occ))+'\n').encode())
 dimensions=collections.Counter();cost_distribution=collections.Counter();crossrank=[]
 with (out/'frontier.json.gz').open('wb')as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=1)as f,(out/'frontier.csv').open('w',newline='')as csvfile:
  writer=csv.writer(csvfile);writer.writerow(['output_id','intrinsic_k','d_Z','n','N','w','r','k']);f.write(b'{"protocols":[');first=True
  for oid,n,N,w,body in db.execute('SELECT f.oid,f.input_n,f.space_N,f.w,c.body FROM frontier f JOIN costs c USING(oid,input_n,space_N,w) ORDER BY f.oid,f.input_n,f.space_N,f.w'):
   row=json.loads(body);assert row['n']<=30
   if not first:f.write(b',')
   first=False;f.write(body.encode());writer.writerow([oid,row['intrinsic_k'],2,n,N,w,row['r'],row['k']]);dimensions[row['intrinsic_k']]+=1;cost_distribution[n,N,w]+=1
  f.write(b'],"schema":"d2-cumulative-nonalternating-frontier-v1","maximum_input_length":30,"exact_distance":2,"complete_within_scope":true}\n')
 with (out/'frontier.csv').open('rb')as src,(out/'frontier.csv.gz').open('wb')as raw,gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=1)as dst:
  import shutil
  shutil.copyfileobj(src,dst)
 for oid, in db.execute('SELECT oid FROM frontier GROUP BY oid HAVING count(*)>1'):
  rows=[json.loads(x[0])for x in db.execute('SELECT body FROM costs JOIN frontier USING(oid,input_n,space_N,w) WHERE oid=?',(oid,))]
  if len({r['r']for r in rows})>1:crossrank.append(dict(output_id=oid,triples=[dict(n=r['n'],N=r['N'],w=r['w'],r=r['r'],k=r['k'])for r in rows]))
 db.close()
 for name in ['costs.sqlite','attained-costs.jsonl.gz','frontier.json.gz','frontier.csv','frontier.csv.gz']:files[name]=sha(out/name)
 report=dict(schema='d2-nonalternating-through30-publication-v1',status='PASS',maximum_input_length=30,exact_distance=2,complete_within_scope=True,scope='All nonzero nonalternating output tensors of exact distance2 through input length30, modulo CNOT+S; the diagonal or repeated-index bilinear form is nonzero. Rank1 full-support protocols are alternating. Complete prior<=29, n30 r2 and all retained n30 r>=3 domains are included. No alternating-sector or higher-length completeness is claimed.',output_equivalence='CNOT+S',pareto_objectives=['n','N','w'],output_classes=frontier_classes,pareto_triples=frontier_count,distinct_admitted_cost_triples=cost_count,input_counts={k:dict(v)for k,v in categories.items()},source_task_categories=dict(tasks),intrinsic_dimensions=dict(dimensions),cost_distribution=[dict(n=n,N=N,w=w,rows=count)for(n,N,w),count in sorted(cost_distribution.items())],cross_rank_tradeoff_classes=len(crossrank),cross_rank_tradeoffs=crossrank,diagonal_projection_matches_prior_certificate=True,diagonal_pareto_triples=len(diagonal_set),original_to_normal_maps_replayed=replayed,files=files,evidence=evidence,source_sha256={str(p.relative_to(D)):sha(p)for p in source_files()},limitations='The SQLite/all-cost stream retains one unchanged full physical witness per distinct admitted cost, with multiplicity of source rows. Dominated prior physical flags need not be re-admitted because the prior complete Pareto frontier suffices. IDs are preserved; the broad named registry contributes only identities, never costs above30. Independent cumulative admission audit is separate.')
 (out/'publication.json').write_text(json.dumps(report,indent=2)+'\n');print(packed(dict(status='PASS',classes=frontier_classes,pareto_triples=frontier_count,costs=cost_count,cross_rank_tradeoffs=len(crossrank),publication_sha256=sha(out/'publication.json'))),flush=True)
if __name__=='__main__':main()
