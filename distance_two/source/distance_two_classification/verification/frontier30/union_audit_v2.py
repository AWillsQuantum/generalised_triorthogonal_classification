"""Independent streamed final-sector union v2 with direct certificate file closure.

No union producer imports. Production certification is impossible until every
externally pinned complete sector exists; partial controls remain partial.
"""
import argparse,collections,csv,gzip,hashlib,itertools,json,pathlib,sqlite3,struct,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import Parser
ROLES=('nonalternating','alternating_closed','alternating10','alternating11');FIELDS=('output_id','intrinsic_k','d_Z','n','N','w','r','k')
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def pack(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def objects(p):
 with(gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:
  s=Parser(f);s.expect('{');seen=set();found=False
  while s.peek()!='}':
   key=s.value();assert key not in seen;seen.add(key);s.expect(':')
   if key=='protocols':found=True;yield from s.array()
   else:s.value()
   if s.peek()=='}':break
   s.expect(',');assert s.peek()!='}'
  s.expect('}');s.end();assert found
MASKS={}
for q in range(1,15):
 terms=sorted((s for k in(1,2,3)for s in itertools.combinations(range(q),k)),key=lambda s:(max(s),len(s),s));MASKS[q]=[sum(1<<(i%64)for i,s in enumerate(terms)if len(s)<=2 and i//64==w)for w in range((len(terms)+63)//64)]
def classify(r):
 q=r['intrinsic_k']
 if 'output_words'in r:
  words=r['output_words'];assert len(words)==len(MASKS[q]);nonalt=any(a&b for a,b in zip(words,MASKS[q]))
 else:assert r['r']==1;nonalt=False
 return'nonalternating'if nonalt else'alternating10'if q==10 else'alternating11'if q==11 else'alternating_closed'
def source_rows(e,c):
 cp=D/e['certificate']
 if e['format']=='json_object_gz':yield from objects(cp.parent/e['file']);return
 if e['format']=='jsonl_gz':
  with gzip.open(cp.parent/e['file'],'rt')as f:
   for line in f:yield json.loads(line)
  return
 assert e['role']=='alternating10'and e['format']=='q10_official_minima'
 folder=D/c['witnesses_and_prior_aliases'];pub=read(folder/'positives.json');aliases={int(i):v for i,v in read(folder/'prior-aliases.json').items()};minima=(cp.parent/c['table']).read_bytes();record=struct.Struct('<IQ10I');count=0
 publication=read(cp.parent/'publication.json')
 with(folder/pub['file']).open('rb')as f,gzip.open(cp.parent/publication['csv'],'rt',newline='')as table:
  csvrows=csv.reader(table);assert next(csvrows)==list(FIELDS)
  for idx,n in enumerate(minima):
   if n==0:continue
   assert 0<n<=30
   if n<30:
    oid,cost=aliases[idx];assert cost==n;r=dict(output_id=oid,intrinsic_k=10,d_Z=2,n=n,N=11,w=11,r=1,k=10,witness_ref=dict(kind='certified-prior-frontier',path='results/frontier-through29.json',sha256='dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55',output_id=oid,cost=[n,11,11]))
   else:
    body=f.read(52);assert len(body)==52;i,key,*logical=record.unpack(body);assert i==idx;r=dict(output_id=f'A10_{key:016x}',intrinsic_k=10,d_Z=2,n=30,N=11,w=11,r=1,k=10,logical_rows=logical,check_rows=[1073741823],column_order_1based=list(range(1,31)),error_coefficient=435,witness_ref=dict(kind='certified-alternating10-catalog',catalog_index=idx,certificate=e['certificate'],certificate_sha256=e['certificate_sha256'],positive_file=str((folder/pub['file']).relative_to(D)),positive_sha256=pub['file_sha256'],record_encoding='<IQ10I'))
   count+=1;assert next(csvrows)==[str(r[x])for x in FIELDS];yield dict(r,catalog_index=idx,output_sector='alternating')
  assert not f.read(1)and next(csvrows,None)is None
 assert count==c['classes']
def main():
 p=argparse.ArgumentParser();p.add_argument('plan',type=pathlib.Path);p.add_argument('plan_sha256');p.add_argument('folder',type=pathlib.Path);p.add_argument('publication_sha256');p.add_argument('audit',type=pathlib.Path);a=p.parse_args();assert not a.audit.exists()and not(a.folder/'certification.json').exists()
 assert sha(a.plan)==a.plan_sha256 and sha(a.folder/'publication.json')==a.publication_sha256;plan=read(a.plan);pub=read(a.folder/'publication.json');assert pub['status']=='PASS'and pub['plan_sha256']==a.plan_sha256
 for name,h in pub['files'].items():assert sha(a.folder/name)==h
 for name,h in pub['evidence'].items():assert sha(D/name)==h
 for name,h in pub['source_sha256'].items():assert sha(D/name)==h
 assert plan['schema']=='d2-frontier30-four-sector-plan-v1'and plan['maximum_input_length']==30;entries=sorted(plan['sectors'],key=lambda e:ROLES.index(e['role']));roles={e['role']for e in entries};assert len(roles)==len(entries)and roles<=set(ROLES);complete=roles==set(ROLES);assert complete==pub['complete_within_scope']and pub['missing_sectors']==sorted(set(ROLES)-roles)
 certificates={}
 for e in entries:
  path=D/e['certificate'];assert sha(path)==e['certificate_sha256'];c=read(path);assert c['status']=='PASS';role=e['role'];certificates[role]=c
  if role=='nonalternating':assert c['schema']=='d2-nonalternating-through30-certification-v1'and c['complete_within_scope']and c['maximum_input_length']==30 and c['exact_distance']==2
  elif role=='alternating_closed':assert c['schema']=='d2-alternating30-closed-sectors-certification-v1'and c['complete_within_stated_sectors']and c['maximum_input_length']==30 and c['exact_distance']==2 and c['excluded_intrinsic_dimensions']==[10,11]
  elif role=='alternating11':assert c['schema']=='d2-alternating11-through30-sector-certification-v1'and c['complete_within_stated_sector']and c['maximum_length']==30 and c['exact_distance']==2 and c['intrinsic_dimension']==11 and c['output_condition']=='alternating'
  else:
   assert c['sector_complete_through30']and c['maximum_input_length']==30 and c['distance']==2 and c['intrinsic_k']==10 and c['alternating']
   assert sha(path.parent/'publication.json')==e['publication_sha256'];presentation=read(path.parent/'publication.json');assert presentation['schema']=='d2-alternating10-through30-frontier-v1'and presentation['status']=='PASS'and presentation['certification_sha256']==e['certificate_sha256']and presentation['rows']==c['classes']and presentation['columns']==list(FIELDS)
   assert sha(path.parent/presentation['csv'])==presentation['csv_sha256'];witness=D/c['witnesses_and_prior_aliases'];assert sha(witness/'positives.json')==presentation['positive_witnesses_sha256']and sha(witness/'independent.json')==presentation['independent_witness_check_sha256'];assert sha(D/'verification/frontier30/ten_table.py')==presentation['source_sha256']
   minima=path.parent/c['table'];assert sha(minima)==c['table_sha256']and minima.stat().st_size==3691560
   positive=read(witness/'positives.json');independent=read(witness/'independent.json');assert positive['status']==independent['status']=='PASS'
   assert independent['positive_receipt_sha256']==sha(witness/'positives.json')and independent['prior_alias_file_sha256']==sha(witness/'prior-aliases.json')
   for filename in('positives.json','independent.json','prior-aliases.json',positive['file']):
    physical=witness/filename;assert sha(physical)==c['evidence'][str(physical.relative_to(D))]
   assert sha(witness/positive['file'])==positive['file_sha256']and(witness/positive['file']).stat().st_size==52*positive['records']
  if role!='alternating10':
   actual_stream=path.parent/e['file'];assert sha(actual_stream)==c['files'][e['file']]
 prior={}
 for row in objects(D/'results/frontier-through29.json'):
  key=(row['output_id'],row['n'],row['N'],row['w']);assert key not in prior;prior[key]=classify(row)
 assert len(prior)==156633 and pub['evidence']['results/frontier-through29.json']=='dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55'and pub['evidence']['results/through29-certification.json']=='c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d'
 expected_prior={k for k,v in prior.items()if v in roles};actual_prior=set();counts=collections.Counter();dimensions=collections.Counter();dist=collections.Counter();hashes={};total=0
 db=sqlite3.connect('file:'+str((a.folder/'index.sqlite').resolve())+'?mode=ro',uri=True);db.execute('PRAGMA cache_size=-65536');db.execute('PRAGMA temp_store=FILE');sql=iter(db.execute('SELECT c.oid,c.input_n,c.space_N,c.w,c.ordinal,i.sector,i.q FROM costs c JOIN identities i USING(oid) ORDER BY c.ordinal'))
 with gzip.open(a.folder/'frontier.jsonl.gz','rt')as f,(a.folder/'frontier.csv').open(newline='')as cf:
  csvrows=csv.reader(cf);assert next(csvrows)==list(FIELDS)
  for entry in entries:
   role=entry['role'];c=certificates[role];h=hashlib.sha256()
   for source in source_rows(entry,c):
    line=f.readline();assert line;row=json.loads(line);assert row==source and classify(row)==role and row['n']<=30 and row['d_Z']==2 and row['N']==row['k']+row['r'];key=(row['output_id'],row['n'],row['N'],row['w']);q=row['intrinsic_k'];assert q<=row['k']and q+1<=row['w']<=row['N']
    if row['n']<30:assert key in expected_prior;actual_prior.add(key)
    assert next(csvrows)==[str(row[x])for x in FIELDS];assert next(sql)==(*key,total,role,q);total+=1;counts[role]+=1;dimensions[q]+=1;dist[row['n'],row['N'],row['w']]+=1;h.update((pack(row)+'\n').encode())
    if total%500000==0:print(pack(dict(rows=total)),flush=True)
   assert counts[role]==(c['classes']if role=='alternating10'else c['pareto_triples']);hashes[role]=h.hexdigest()
  assert not f.readline()and next(csvrows,None)is None and next(sql,None)is None
 assert actual_prior==expected_prior and len(actual_prior)==pub['retained_prior_rows']==pub['required_prior_rows'];assert len(prior)-len(actual_prior)==pub['prior_rows_awaiting_missing_sectors']
 if complete:assert actual_prior==prior.keys()
 assert hashes==pub['source_record_sha256']and total==pub['pareto_triples'];assert {str(k):v for k,v in dimensions.items()}==pub['intrinsic_dimensions'];assert [dict(n=n,N=N,w=w,rows=v)for(n,N,w),v in sorted(dist.items())]==pub['cost_distribution']
 assert db.execute('SELECT count(*)FROM costs').fetchone()[0]==total;classes=dict(db.execute('SELECT sector,count(*)FROM identities GROUP BY sector'));assert sum(classes.values())==pub['output_classes']
 for role,c in certificates.items():assert classes[role]==(c['classes']if role=='alternating10'else c['output_classes'])and pub['sector_counts'][role]==dict(classes=classes[role],rows=counts[role])
 assert not db.execute('SELECT 1 FROM identities i WHERE NOT EXISTS(SELECT 1 FROM costs c WHERE c.oid=i.oid)LIMIT 1').fetchone();db.close()
 with gzip.open(a.folder/'frontier.csv.gz','rb')as f,(a.folder/'frontier.csv').open('rb')as g:
  while block:=f.read(1048576):assert block==g.read(len(block))
  assert not g.read(1)
 pf=read(D/plan['domain_preflight']);assert sha(D/plan['domain_preflight'])==plan['domain_preflight_sha256']and pf['status']=='PASS'and pf['maximum_input_length']==30 and pf['exact_distance']==2 and pf['retained']==7419 and pf['closed_physical_or_Pareto_tasks']==7417 and sorted(x['k']for x in pf['unit_tasks_requiring_final_sector_certificates'])==[10,11]
 report=dict(schema='d2-through30-independent-four-sector-union-v1',status='PASS',complete_within_scope=complete,missing_sectors=sorted(set(ROLES)-roles),plan_path=str(a.plan.resolve().relative_to(D)),plan_sha256=a.plan_sha256,publication_sha256=a.publication_sha256,output_classes=sum(classes.values()),pareto_triples=total,exact_prior_rows_retained=len(actual_prior),prior_rows_awaiting_missing_sectors=len(prior)-len(actual_prior),source_sha256={str(path.relative_to(D)):sha(path)for path in[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py']},checks=['Every row and reconstructable witness matches the independently pinned source sector','The admitted invariant sectors are disjoint and every output ID/cost is unique within the indexed union','Every required prior<=29(output_id,n,N,w) is retained exactly; no relabeling or replacement by a length30 row','CSV,gzip,SQL keys/type columns, counts and source record digests replay exactly','Missing sector certificates prohibit a whole-cutoff certification'])
 a.audit.write_text(json.dumps(report,indent=2)+'\n')
 if complete:
  cert=dict(schema='d2-through30-four-sector-certification-v1',status='PASS',complete_within_scope=True,maximum_input_length=30,exact_distance=2,output_equivalence='Nonzero intrinsic output tensor up to CNOT and S',pareto_objectives=['n','N','w'],output_classes=sum(classes.values()),pareto_triples=total,exact_prior_rows_retained=len(actual_prior),plan=dict(path=str(a.plan.resolve().relative_to(D)),sha256=a.plan_sha256),source_sector_certificates={e['role']:dict(path=e['certificate'],sha256=e['certificate_sha256'])for e in entries},publication_sha256=a.publication_sha256,files=pub['files'],independent_audit=dict(path=str(a.audit.resolve().relative_to(D)),sha256=sha(a.audit)),domain_preflight=dict(path=plan['domain_preflight'],sha256=plan['domain_preflight_sha256']),finite_id_scope='All source finite-sector aliases/scopes are retained; no finite output ID is promoted to a universal normal form.',witness_contract='Full source rows are preserved. Compact witnesses resolve through their pinned sector certificates, physical-corpus ordinals/basis records or certified earlier frontier; no witness above length30 is admitted.')
  (a.folder/'certification.json').write_text(json.dumps(cert,indent=2)+'\n')
 print(pack(dict(status='PASS',complete=complete,rows=total,classes=sum(classes.values()),audit_sha256=sha(a.audit))),flush=True)
if __name__=='__main__':main()
