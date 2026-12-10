"""Independent exact-set replay of the cumulative nonalternating <=30 merge.

No merge-producer imports. Reconstruct every source cost, original identity,
retained first witness, multiplicity and Pareto antichain before certification.
Physical/code and canonicalizer completeness are inherited through pinned,
already independently replayed source certificates, not invented here.
"""
import collections,csv,gzip,hashlib,itertools,json,pathlib,sqlite3,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import Parser
sys.path.insert(0,str(D/'verification/rank2_gluing'));from audit_aliases import image
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def digest(v):return hashlib.sha256(canonical(v).encode()).hexdigest()
def read(p):
 with(gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:return json.load(f)
def rows(p):
 with(gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:
  parser=Parser(f);parser.expect('{');seen=set();found=False
  while parser.peek()!='}':
   key=parser.value();assert isinstance(key,str)and key not in seen;seen.add(key);parser.expect(':')
   if key=='protocols':found=True;yield from parser.array()
   else:parser.value()
   if parser.peek()=='}':break
   parser.expect(',');assert parser.peek()!='}'
  parser.expect('}');parser.end();assert found
def shape(q,words):
 ss=sorted((s for size in(1,2,3)for s in itertools.combinations(range(q),size)),key=lambda s:(max(s),len(s),s))
 assert len(words)==(len(ss)+63)//64 and words[-1]>>(len(ss)%64 or 64)==0
 bits={s:(words[i//64]>>(i%64))&1 for i,s in enumerate(ss)}
 return any(v for s,v in bits.items()if len(s)<=2),any(v for s,v in bits.items()if len(s)==1)
def main():
 folder=pathlib.Path(sys.argv[1]).resolve();pin=sys.argv[2];auditpath=pathlib.Path(sys.argv[3]).resolve();assert not auditpath.exists()and not(folder/'certification.json').exists()
 assert sha(folder/'publication.json')==pin;p=read(folder/'publication.json');assert p['status']=='PASS'and p['maximum_input_length']==30 and p['complete_within_scope']
 for name,h in p['files'].items():assert sha(folder/name)==h
 for name,h in p['evidence'].items():assert sha(D/name)==h
 for name,h in p['source_sha256'].items():assert sha(D/name)==h
 assert p['evidence']['results/through29-certification.json']=='c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d'
 assert p['evidence']['results/frontier-through29.json']=='dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55'
 assert p['evidence']['results/rank2-n30-v1/certification.json']=='a013e979cfba5f02652cdc66a8bfaedb5a0fe570e399394a39b3f36ab0a5b4a8'
 aliases=read(D/'results/rank2-original-n30-aliases/aliases.json');named=read(D/'results/verified-named-nonalternating-28-29-31-33.json.gz');normal={};bykey={}
 def add(oid,q,words,basis,norm):
  assert image(q,words,basis)==norm;key=str(q)+'_'+''.join(f'{x:016x}'for x in norm)
  if oid in normal:assert normal[oid]==(q,words,key)
  if key in bykey:assert bykey[key]==oid
  normal[oid]=(q,words,key);bykey[key]=oid
 for key,v in named['bounded'].items():
  q,text=key.split('_');textold=v['output_id'].split('_')[1];words=[int(textold[i:i+16],16)for i in range(0,len(textold),16)];norm=[int(text[i:i+16],16)for i in range(0,len(text),16)];add(v['output_id'],int(q),words,v['basis'],norm)
 for oid,v in aliases['records'].items():
  if v['bounded']:add(oid,v['q'],v['words'],v['primary_to_normal_basis'],v['normalized_words'])
 unsupported=set(named['unbounded'])|set(aliases['unsupported_original_ids']);costs={};classes={};groups=collections.defaultdict(collections.Counter);allcosts=collections.defaultdict(set)
 def observe(row,source,idx,group):
  groups[group]['all_rows']+=1;q=row['intrinsic_k'];words=row['output_words'];oid=row['output_id'];nonalt,diagonal=shape(q,words)
  if not nonalt:groups[group]['alternating_rows']+=1;return
  groups[group]['nonalternating_rows']+=1
  assert row['n']<=30 and row['d_Z']==2 and row['N']==row['k']+row['r']and q+1<=row['w']<=row['N']
  normalized=None
  if group=='rank2':
   assert not diagonal and row['r']==2 and row['n']==30
   if 'normalized_key'in row:
    text=row['normalized_key'];assert int(text[:2],16)==q;normalized=str(q)+'_'+text[2:]
    if oid.startswith('NQ'):
     assert oid=='NQ'+normalized and normalized not in bykey
     assert words==[int(text[i:i+16],16)for i in range(2,len(text),16)]
    else:assert normal[oid]==(q,words,normalized)
   else:assert oid.startswith('GQ11_')and q==11
  elif not diagonal:
   if oid in normal:assert normal[oid][:2]==(q,words);normalized=normal[oid][2]
   else:assert oid in unsupported
  if not oid.startswith('NQ'):
   text=oid.split('_')[1];assert words==[int(text[i:i+16],16)for i in range(0,len(text),16)]
  desc=(q,words,normalized,int(diagonal))
  if oid in classes:assert classes[oid]==desc
  else:classes[oid]=desc
  triple=tuple(row[x]for x in('n','N','w'));key=(oid,*triple);allcosts[oid].add(triple)
  if key not in costs:costs[key]=[digest(row),source,idx,0]
  costs[key][3]+=1
 for i,row in enumerate(rows(D/'results/frontier-through29.json')):observe(row,'results/frontier-through29.json',i,'prior')
 coverage=read(D/'results/n30-ranks3-through8-coverage.json');types=collections.Counter()
 for idx,info in sorted(coverage['task_coverage'].items(),key=lambda x:int(x[0])):
  types[info['kind']]+=1
  if info['kind']=='constructive_strict_pareto_dominance':continue
  assert info['kind']in('explicit_tensor_and_optimal_width','original_canonicalization_and_optimal_width')
  path=D/info['receipt'];assert p['evidence'][info['receipt']]==info['sha256'];v=read(path);assert len(v['candidates'])==info['candidates']
  for i,row in enumerate(v['candidates']):assert row['r']>=3 and row['n']==30;observe(row,info['receipt'],i,'ranks3plus')
 for i,row in enumerate(rows(D/'results/rank2-n30-v1/frontier.json.gz')):observe(row,'results/rank2-n30-v1/frontier.json.gz',i,'rank2')
 assert dict(types)==p['source_task_categories']and {k:dict(v)for k,v in groups.items()}==p['input_counts'];assert sum(types.values())==7256 and groups['ranks3plus']['all_rows']==232430 and groups['rank2']['nonalternating_rows']==176668
 print(canonical(dict(stage='inputs',classes=len(classes),costs=len(costs))),flush=True)
 expected=set()
 for oid,triples in allcosts.items():
  for a in triples:
   if not any(b!=a and all(x<=y for x,y in zip(b,a))for b in triples):expected.add((oid,*a))
 assert len(costs)==p['distinct_admitted_cost_triples']and len(expected)==p['pareto_triples']and len(allcosts)==p['output_classes']
 db=sqlite3.connect('file:'+str(folder/'costs.sqlite')+'?mode=ro',uri=True);sqlseen=set()
 for oid,n,N,w,body,source,index,occ in db.execute('SELECT * FROM costs'):
  key=oid,n,N,w;assert key not in sqlseen;sqlseen.add(key);assert[digest(json.loads(body)),source,index,occ]==costs[key]
 assert sqlseen==costs.keys();assert set(db.execute('SELECT * FROM frontier'))==expected
 sqlclasses={oid:(q,json.loads(words),key,diagonal)for oid,q,words,key,diagonal in db.execute('SELECT * FROM classes')};assert sqlclasses==classes;db.close()
 streamseen=set()
 with gzip.open(folder/'attained-costs.jsonl.gz','rt')as f:
  for line in f:
   obj=json.loads(line);row=obj['protocol'];key=(row['output_id'],*(row[x]for x in('n','N','w')));assert key not in streamseen;streamseen.add(key);assert[digest(row),obj['source'],obj['source_index'],obj['occurrences']]==costs[key]
 assert streamseen==costs.keys();frontseen=set();expectedcsv=[];diagonal=set();dimensions=collections.Counter();distribution=collections.Counter();ranks=collections.defaultdict(set)
 for row in rows(folder/'frontier.json.gz'):
  oid=row['output_id'];n,N,w=(row[x]for x in('n','N','w'));key=oid,n,N,w;assert key not in frontseen;frontseen.add(key);assert key in expected and digest(row)==costs[key][0];q=row['intrinsic_k'];dimensions[q]+=1;distribution[n,N,w]+=1;ranks[oid].add(row['r'])
  expectedcsv.append([oid,str(q),'2',str(n),str(N),str(w),str(row['r']),str(row['k'])])
  if classes[oid][3]:diagonal.add(key)
 assert frontseen==expected
 with(folder/'frontier.csv').open(newline='')as f:
  csvrows=csv.reader(f);assert next(csvrows)==['output_id','intrinsic_k','d_Z','n','N','w','r','k'];assert list(csvrows)==expectedcsv
 assert gzip.decompress((folder/'frontier.csv.gz').read_bytes())==(folder/'frontier.csv').read_bytes()
 dc=read(D/'results/nonzero-diagonal-through31/certificate.json');assert dc['status']=='PASS'and dc['complete_within_scope'];assert sha(D/'results/nonzero-diagonal-through31/frontier.json.gz')==dc['frontier_sha256']
 assert diagonal=={(r['output_id'],r['n'],r['N'],r['w'])for r in rows(D/'results/nonzero-diagonal-through31/frontier.json.gz')if r['n']<=30}and len(diagonal)==4782
 assert {str(k):v for k,v in dimensions.items()}==p['intrinsic_dimensions'];assert [dict(n=n,N=N,w=w,rows=c)for(n,N,w),c in sorted(distribution.items())]==p['cost_distribution'];assert sum(len(v)>1 for v in ranks.values())==p['cross_rank_tradeoff_classes']
 report=dict(schema='d2-nonalternating-through30-independent-merge-audit-v1',status='PASS',publication_sha256=pin,source_sha256={str(v.relative_to(D)):sha(v)for v in[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py',D/'verification/rank2_gluing/audit_aliases.py']},complete_within_scope=True,maximum_input_length=30,output_classes=len(classes),distinct_cost_triples=len(costs),pareto_triples=len(expected),diagonal_projection_triples=len(diagonal),cross_rank_tradeoff_classes=p['cross_rank_tradeoff_classes'],checks=['Every pinned source row independently filtered by tensor diagonal/bilinear coefficients','Every original-to-normal registry basis replayed; no original primary ID changed','All source cost triples and first physical witnesses/multiplicities reconstructed independently','SQLite class/cost tables, lossless cost stream, full frontier and CSV/gzip exactly agree','Pareto set recomputed independently with all three costs and no check-rank shortcut','Complete nonzero-diagonal projection agrees with separate certified sector, restricted to costs<=30'],physical_trust='Unchanged source physical witnesses, optimal widths and CNOT+S identities are admitted from independently verified through29, r>=3 and rank2 certificates; this audit independently validates cumulative assembly rather than claiming a fresh 4.38-million-matrix replay.')
 auditpath.write_text(json.dumps(report,indent=2)+'\n')
 cert=dict(schema='d2-nonalternating-through30-certification-v1',status='PASS',complete_within_scope=True,maximum_input_length=30,exact_distance=2,output_equivalence='CNOT+S',scope=p['scope'],pareto_objectives=['n','N','w'],output_classes=len(classes),pareto_triples=len(expected),distinct_admitted_cost_triples=len(costs),cross_rank_tradeoff_classes=p['cross_rank_tradeoff_classes'],publication_sha256=pin,files=p['files'],independent_audit=dict(path=str(auditpath.relative_to(D)),sha256=sha(auditpath)),source_certificates={name:p['evidence'][name]for name in('results/through29-certification.json','results/n30-ranks3-through8-coverage.json','results/rank2-n30-v1/certification.json')},rank1_scope_proof='For full-support rank-one H its nonzero row is the all-ones vector. Mixed trilinearity forces x dot y=0 for all full rows x,y, so T(x,x,y)=0. Its tensor is alternating and contributes no output to this sector.',limitations='This is the complete nonalternating sector only. Alternating output classes require their separate complete sectors; this certificate does not claim the entire distance-two classification complete through30.')
 (folder/'certification.json').write_text(json.dumps(cert,indent=2)+'\n');print(canonical(dict(status='PASS',audit_sha256=sha(auditpath),certification_sha256=sha(folder/'certification.json'),classes=len(classes),pareto_triples=len(expected))),flush=True)
if __name__=='__main__':main()
