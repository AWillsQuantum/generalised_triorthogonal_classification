"""Independent streaming source/identity/width admission for closed <=30 sectors."""
import collections,csv,gzip,hashlib,itertools,json,pathlib,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import object_events
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def pack(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
MASKS={}
for q in range(1,15):
 terms=sorted((v for k in(1,2,3)for v in itertools.combinations(range(q),k)),key=lambda v:(max(v),len(v),v));MASKS[q]=[sum(1<<(i%64)for i,v in enumerate(terms)if i//64==w and len(v)<=2)for w in range((len(terms)+63)//64)]
def alt(q,words):return len(words)==len(MASKS[q])and not any(a&b for a,b in zip(words,MASKS[q]))
def main():
 folder=pathlib.Path(sys.argv[1]).resolve();pin=sys.argv[2];out=pathlib.Path(sys.argv[3]).resolve();assert not out.exists()and not(folder/'certification.json').exists();assert sha(folder/'publication.json')==pin;p=read(folder/'publication.json')
 assert p['status']=='PASS'and p['maximum_input_length']==30 and p['excluded_intrinsic_dimensions']==[10,11]
 for name,h in p['files'].items():assert sha(folder/name)==h
 for name,h in p['evidence'].items():assert sha(D/name)==h
 for name,h in p['source_sha256'].items():assert sha(D/name)==h
 assert p['evidence']['results/frontier-through29.json']=='dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55'
 assert p['evidence']['results/through29-certification.json']=='c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d'
 small=[];old13=[]
 for kind,key,r in object_events(D/'results/frontier-through29.json'):
  if kind!='item'or key!='protocols':continue
  if r['intrinsic_k']<=8 and alt(r['intrinsic_k'],r['output_words']):small.append(r)
  if r['intrinsic_k']==13:old13.append(r)
 mass=read(D/'verification/alternating_mass/audit-through8.json');assert mass['status']=='PASS'and {r['output_id']for r in mass['records']}=={r['output_id']for r in small}and len(small)==31
 q9=read(D/'results/alternating-nine-global-pareto.json');q13=read(D/'results/unit30-q13-v1/unit13-pareto-task.json');q14=read(D/'results/sector-q14-through31.json')
 prior13ids={r['output_id']for r in old13};assert len(prior13ids)==135;assert not(prior13ids&{r['output_id']for r in q13['candidates']})
 def expected():
  for r in small:yield r,'prior-through29-q1-8'
  for r in q9['protocols']:
   if r['n']<=30:yield r,'global-q9'
  with gzip.open(D/'results/intrinsic12-through31/frontier.jsonl.gz','rt')as f:
   for line in f:
    r=json.loads(line)
    if r['n']<=30 and r['output_sector']=='alternating':yield r,'combined-q12'
  for r in old13+q13['candidates']:
   if r['n']<=30:yield r,'combined-q13'
  for r in q14['frontier']:
   if r['n']<=30:yield dict(r,output_id='LQ14L31_'+r['local_output_label'],intrinsic_k=14,k=14,r=1,d_Z=2,canonicalization='finite-intrinsic14-through31-class-v1',output_identity_scope='Complete alternating intrinsic14 sector through input length31; local_output_label remains the exact prior alias.'),'finite-q14'
 counts=collections.Counter();sourcecounts=collections.Counter();costs=collections.Counter();sourcehash={};total=0;scoped=collections.Counter();q14aliases=set();samples={}
 with gzip.open(folder/'frontier.jsonl.gz','rt')as result,(folder/'frontier.csv').open(newline='')as csvfile:
  csvrows=csv.reader(csvfile);assert next(csvrows)==['output_id','intrinsic_k','d_Z','n','N','w','r','k']
  for expected_row,source in expected():
   line=result.readline();assert line;row=json.loads(line);assert row==dict(expected_row,output_sector='alternating');q=row['intrinsic_k'];n=row['n'];assert n<=30 and q not in(10,11)and row['d_Z']==2 and row['N']==row['w']==q+1 and row['r']==1 and row['k']==q
   if 'output_words'in row:assert alt(q,row['output_words'])
   else:
    assert q==14;L=[int(x[::-1],2)for x in row['generator_matrix_rows'][:-1]];assert len(L)==14 and all((a&b).bit_count()%2==0 for a,b in itertools.combinations_with_replacement(L,2));label=row['local_output_label'];assert label not in q14aliases;q14aliases.add(label);assert row['output_id']=='LQ14L31_'+label
   assert next(csvrows)==[str(row[x])for x in('output_id','intrinsic_k','d_Z','n','N','w','r','k')]
   if 'schedule'in row:
    assert row['schedule']['width']==row['w']and sorted(row['schedule']['order_1based'])==list(range(1,n+1))
   else:
    assert q==12 and row['column_order_1based']==list(range(1,n+1))and row['check_rows']==[(1<<n)-1]and len(row['logical_rows'])==12 and row['schedule_certificate']=='unit-width-certificate.json'
   sourcehash.setdefault(source,hashlib.sha256()).update((pack(row)+'\n').encode());counts[q]+=1;sourcecounts[source]+=1;costs[q,n,row['N'],row['w']]+=1;total+=1
   if row['output_id'].startswith(('FQ','LQ')):scoped[q]+=1
   kind=(q,'finite'if row['output_id'].startswith(('FQ','LQ'))else 'bounded'if row['output_id'].startswith('NQ')else 'original');samples.setdefault(kind,row)
   if total%500000==0:print(pack(dict(rows=total)),flush=True)
  assert not result.readline()and next(csvrows,None)is None
 assert total==p['output_classes']==p['pareto_triples']==2939248 and counts[9]==316 and counts[12]==2901499 and counts[13]==36976 and counts[14]==426
 assert {str(k):v for k,v in counts.items()}==p['intrinsic_dimensions']and dict(sourcecounts)==p['source_counts'];assert {k:v.hexdigest()for k,v in sourcehash.items()}==p['source_transformed_sha256'];assert [dict(intrinsic_k=q,n=n,N=N,w=w,rows=c)for(q,n,N,w),c in sorted(costs.items())]==p['cost_distribution']
 # Fresh small sample schedule reconstruction validates the compact contract;
 # complete tensor/width replay remains explicitly bound to source certificates.
 sys.path.insert(0,str(D.parent/'research/verification'));from width import schedule
 sampled=[]
 for kind,row in samples.items():
  matrix=row.get('generator_matrix_rows')or[format(v,f'0{row["n"]}b')[::-1]for v in row['logical_rows']+row['check_rows']];order=row['schedule']['order_1based']if 'schedule'in row else row['column_order_1based'];s=schedule(matrix,row['k'],order);assert s['width']==row['w'];sampled.append(dict(intrinsic_k=kind[0],identity_kind=kind[1],output_id=row['output_id'],width=s['width']))
 with gzip.open(folder/'frontier.csv.gz','rb')as compressed,(folder/'frontier.csv').open('rb')as literal:
  while a:=compressed.read(1048576):assert a==literal.read(len(a))
  assert not literal.read(1)
 assert sha(folder/'unit-width-certificate.json')==sha(D/'results/intrinsic12-through31/unit-width-certificate.json')
 report=dict(schema='d2-alternating30-closed-independent-admission-v1',status='PASS',publication_sha256=pin,maximum_input_length=30,complete_within_stated_sectors=True,included_intrinsic_dimensions=p['included_intrinsic_dimensions'],excluded_intrinsic_dimensions=[10,11],output_classes=total,pareto_triples=total,intrinsic_dimensions=dict(counts),scoped_id_counts=dict(scoped),q14_original_aliases_preserved=len(q14aliases),q9_above_cutoff_classes_excluded=1,all_135_prior_q13_classes_preserved=True,compact_schedule_reconstruction_samples=sampled,source_sha256={str(v.relative_to(D.parent)):sha(v)for v in[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py',D.parent/'research/verification/width.py']},scope='Every emitted record is independently matched against its pinned certified source, including all physical masks, output basis, original ID, cost and literal/compact schedule. CSV and gzip round-trip exactly. All costs are<=30. Exact source class uniqueness and completeness remain bound to previously independent algebra/physical/census certificates; this integration does not claim another3-million-tensor canonicalization.')
 out.write_text(json.dumps(report,indent=2)+'\n')
 cert=dict(schema='d2-alternating30-closed-sectors-certification-v1',status='PASS',complete_within_stated_sectors=True,maximum_input_length=30,exact_distance=2,output_equivalence='CNOT+S',included_intrinsic_dimensions=p['included_intrinsic_dimensions'],excluded_intrinsic_dimensions=[10,11],output_classes=total,pareto_triples=total,pareto_objectives=['n','N','w'],intrinsic_dimensions=dict(counts),files=p['files'],publication_sha256=pin,independent_audit=dict(path=str(out.relative_to(D)),sha256=sha(out)),finite_identity_scope=p['identity_scope'],witness_contract=p['witness_contract'],scope=p['scope'])
 (folder/'certification.json').write_text(json.dumps(cert,indent=2)+'\n');print(pack(dict(status='PASS',classes=total,certificate_sha256=sha(folder/'certification.json'),audit_sha256=sha(out))),flush=True)
if __name__=='__main__':main()
