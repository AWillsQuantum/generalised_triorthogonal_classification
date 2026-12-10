"""Strict four-sector contracts and streaming row readers for cutoff30."""
import csv,gzip,hashlib,json,pathlib,struct,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import Parser
ROLES=('nonalternating','alternating_closed','alternating10','alternating11')
FIELDS=('output_id','intrinsic_k','d_Z','n','N','w','r','k')
PRIOR='results/frontier-through29.json'
PRIOR_SHA='dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55'
PRIOR_CERT='results/through29-certification.json'
PRIOR_CERT_SHA='c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def pack(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def protocols(p):
 with(gzip.open(p,'rt')if str(p).endswith('.gz')else p.open())as f:
  parser=Parser(f);parser.expect('{');seen=set();found=False
  while parser.peek()!='}':
   key=parser.value();assert isinstance(key,str)and key not in seen;seen.add(key);parser.expect(':')
   if key=='protocols':found=True;yield from parser.array()
   else:parser.value()
   if parser.peek()=='}':break
   parser.expect(',');assert parser.peek()!='}'
  parser.expect('}');parser.end();assert found
def alternating(q,words):
 bit=0
 for j in range(q):
  for _ in range(j+1):
   if words[bit//64]>>(bit%64)&1:return False
   bit+=1
  bit+=j*(j-1)//2
 return True
def role_for(row):
 if 'output_words'in row:
  if not alternating(row['intrinsic_k'],row['output_words']):return 'nonalternating'
 elif row['r']!=1:raise ValueError('An untyped tensor requires explicit invariant sector evidence')
 q=row['intrinsic_k'];return 'alternating10'if q==10 else'alternating11'if q==11 else'alternating_closed'
def load_plan(path,pin,partial):
 assert sha(path)==pin;plan=read(path);assert plan['schema']=='d2-frontier30-four-sector-plan-v1'and plan['maximum_input_length']==30
 entries=plan['sectors'];roles=[x['role']for x in entries];assert len(roles)==len(set(roles))and set(roles)<=set(ROLES)
 if not partial:assert set(roles)==set(ROLES),'All four complete sector certificates are required before production'
 assert sha(D/PRIOR)==PRIOR_SHA and sha(D/PRIOR_CERT)==PRIOR_CERT_SHA
 evidence={PRIOR:PRIOR_SHA,PRIOR_CERT:PRIOR_CERT_SHA};admitted=[]
 for e in sorted(entries,key=lambda e:ROLES.index(e['role'])):
  cp=D/e['certificate'];assert sha(cp)==e['certificate_sha256'];c=read(cp);assert c['status']=='PASS';evidence[e['certificate']]=e['certificate_sha256'];role=e['role']
  if role=='nonalternating':assert c['schema']=='d2-nonalternating-through30-certification-v1'and c['complete_within_scope']and c['maximum_input_length']==30 and c['exact_distance']==2
  elif role=='alternating_closed':assert c['schema']=='d2-alternating30-closed-sectors-certification-v1'and c['complete_within_stated_sectors']and c['maximum_input_length']==30 and c['exact_distance']==2 and c['excluded_intrinsic_dimensions']==[10,11]
  elif role=='alternating11':assert c['schema']=='d2-alternating11-through30-sector-certification-v1'and c['complete_within_stated_sector']and c['maximum_length']==30 and c['exact_distance']==2 and c['intrinsic_dimension']==11 and c['output_condition']=='alternating'
  else:
   assert c['sector_complete_through30']and c['maximum_input_length']==30 and c['distance']==2 and c['intrinsic_k']==10 and c['alternating']and c['N']==c['w']==11
  if role=='alternating10':
   assert e['format']=='q10_official_minima';table=cp.parent/c['table'];assert sha(table)==c['table_sha256'];evidence[str(table.relative_to(D))]=c['table_sha256'];positive=D/c['witnesses_and_prior_aliases'];p=read(positive/'positives.json');a=read(positive/'independent.json');assert p['status']==a['status']=='PASS'and a['positive_receipt_sha256']==sha(positive/'positives.json')and a['prior_alias_file_sha256']==sha(positive/'prior-aliases.json')
   for file in['positives.json','independent.json','prior-aliases.json',p['file']]:
    full=positive/file;name=str(full.relative_to(D));h=sha(full);assert c['evidence'][name]==h;evidence[name]=h
   assert sha(positive/p['file'])==p['file_sha256'];counts=(c['classes'],c['classes'])
  else:
   assert e['format']in('json_object_gz','jsonl_gz');stream=cp.parent/e['file'];assert c['files'][e['file']]==sha(stream);evidence[str(stream.relative_to(D))]=c['files'][e['file']];counts=(c['output_classes'],c['pareto_triples'])
  admitted.append(dict(entry=e,certificate=c,counts=counts))
 preflight=D/plan['domain_preflight'];assert sha(preflight)==plan['domain_preflight_sha256'];pf=read(preflight);assert pf['status']=='PASS'and pf['maximum_input_length']==30 and pf['exact_distance']==2 and pf['retained']==7419 and pf['closed_physical_or_Pareto_tasks']==7417 and sorted(t['k']for t in pf['unit_tasks_requiring_final_sector_certificates'])==[10,11]
 evidence[plan['domain_preflight']]=plan['domain_preflight_sha256']
 return plan,admitted,evidence
def sector_rows(item):
 e=item['entry'];c=item['certificate'];cp=D/e['certificate'];role=e['role']
 if e['format']=='json_object_gz':yield from protocols(cp.parent/e['file']);return
 if e['format']=='jsonl_gz':
  with gzip.open(cp.parent/e['file'],'rt')as f:
   for line in f:yield json.loads(line)
  return
 assert role=='alternating10'and e['format']=='q10_official_minima'
 positive=D/c['witnesses_and_prior_aliases'];p=read(positive/'positives.json');prior={int(i):v for i,v in read(positive/'prior-aliases.json').items()};minima=(cp.parent/c['table']).read_bytes();record=struct.Struct('<IQ10I');count=0
 with(positive/p['file']).open('rb')as physical:
  for index,n in enumerate(minima):
   if not n:continue
   assert n<=30
   if n<30:
    oid,oldn=prior[index];assert oldn==n;row=dict(output_id=oid,intrinsic_k=10,d_Z=2,n=n,N=11,w=11,r=1,k=10,witness_ref=dict(kind='certified-prior-frontier',path=PRIOR,sha256=PRIOR_SHA,output_id=oid,cost=[n,11,11]))
   else:
    raw=physical.read(record.size);assert len(raw)==record.size;i,key,*logical=record.unpack(raw);assert i==index
    row=dict(output_id=f'A10_{key:016x}',intrinsic_k=10,d_Z=2,n=30,N=11,w=11,r=1,k=10,logical_rows=logical,check_rows=[(1<<30)-1],column_order_1based=list(range(1,31)),error_coefficient=435,witness_ref=dict(kind='certified-alternating10-catalog',catalog_index=index,certificate=e['certificate'],certificate_sha256=e['certificate_sha256'],positive_file=str((positive/p['file']).relative_to(D)),positive_sha256=p['file_sha256'],record_encoding='<IQ10I'))
   row['catalog_index']=index;row['output_sector']='alternating';count+=1;yield row
  assert not physical.read(1)
 assert count==c['classes']
