"""Stream already certified closed alternating sectors into a <=30 assembly."""
import collections,csv,gzip,hashlib,json,pathlib,shutil,sys
D=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import object_events
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def alternating(q,words):
 i=0
 for c in range(q):
  for _ in range(c+1):
   if words[i//64]>>(i%64)&1:return False
   i+=1
  i+=c*(c-1)//2
 return True
PINS={
 'results/frontier-through29.json':'dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55',
 'results/through29-certification.json':'c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d',
 'results/intrinsic12-through31/certification.json':'85b365dea805527c679beb50adc7a7748d7f3aacd74a1426cb9e9f3976d3f229',
 'results/intrinsic13-through31/certificate.json':'d23d5df36afb8b987c3d90a50182d07dd100f8c4fce96184512fc4e247ff03b8',
 'results/sector-q14-through31.json':'67ca69c0cad935fa98e7d8d74f48267eeaa62e078f3b4abd45be935d77ecc934',
 'results/alternating-nine-global-pareto.json':'b679d69c6cb43f743e8cf3fb9fd4706ca4cbdb7386195aae2e4808d9d30b0a32',
 'verification/alternating_mass/audit-through8.json':'69f00bf9dcfa97c4d43adb5e8e5ce67c4c20390baab416f68a0a4831d63023a3',
 'verification/alternating_mass/independent-group-orders-through8.json':'d7896c09e7b6ae1ebf886ae795fdf555b3790ff5ddf243353fc1a24e3de87e34',
 'verification/alternating_mass/review-scope-v2.json':'251ee993fbebb67044ba7216427d0b8da7b5bce5ce31fdaf1ac4ae05e635a0d2',
 'verification/intrinsic_normalization/independent-sectors-final.json':'288da751a96053f094637fab8e691de369902f548479d55e1405d40102e0a427',
}
def main():
 out=pathlib.Path(sys.argv[1]).resolve();assert not out.exists();out.mkdir(parents=True);evidence={}
 def pin(name,h=None):
  p=D/name;assert sha(p)==(h or PINS[name]);evidence[name]=sha(p);return p
 for name,h in PINS.items():pin(name,h)
 cert29=read(D/'results/through29-certification.json');assert cert29['status']=='PASS'and cert29['complete_within_scope']
 smallmass=read(D/'verification/alternating_mass/audit-through8.json');assert smallmass['status']=='PASS';smallids={v['output_id']for v in smallmass['records']};assert len(smallids)==31
 small=[];old13=[]
 for kind,key,row in object_events(D/'results/frontier-through29.json'):
  if kind!='item'or key!='protocols':continue
  q=row['intrinsic_k']
  if q<=8 and alternating(q,row['output_words']):small.append(row)
  if q==13:assert alternating(q,row['output_words']);old13.append(row)
 assert len(small)==31 and {r['output_id']for r in small}==smallids and all(r['N']==r['w']==r['intrinsic_k']+1 for r in small)
 nine=read(D/'results/alternating-nine-global-pareto.json');assert nine['status']=='PASS'and nine['complete_for_all_input_lengths']and len(nine['protocols'])==317
 c12=read(D/'results/intrinsic12-through31/certification.json');assert c12['status']=='PASS'and c12['complete_for_pareto_in_stated_sector']
 for name,h in c12['files_sha256'].items():pin('results/intrinsic12-through31/'+name,h)
 pin(c12['independent_audit'],c12['independent_audit_sha256']);pin(c12['independent_checker_build_and_controls'],c12['independent_checker_build_and_controls_sha256'])
 c13=read(D/'results/intrinsic13-through31/certificate.json');assert c13['status']=='PASS'and c13['complete_within_scope'];table13=pin('results/intrinsic13-through31/table.csv',c13['table_sha256'])
 for name,h in c13['evidence'].items():pin(name,h)
 task13=read(D/'results/unit30-q13-v1/unit13-pareto-task.json');assert task13['task_complete_for_pareto'];all13=old13+task13['candidates'];assert len(all13)==36976 and len({r['output_id']for r in all13})==36976
 with table13.open(newline='')as f:expected13={(r['output_id'],int(r['n']),int(r['N']),int(r['w']))for r in csv.DictReader(f)}
 assert expected13=={(r['output_id'],r['n'],r['N'],r['w'])for r in all13}
 q14=read(D/'results/sector-q14-through31.json');assert q14['sector_complete']and q14['classified_output_classes']==426
 a14=read(D/'verification/intrinsic_normalization/independent-sectors-final.json');assert a14['status']=='PASS'and any(s['sector_sha256']==PINS['results/sector-q14-through31.json']and s['status']=='PASS'for s in a14['sectors'])
 unitcert=D/'results/intrinsic12-through31/unit-width-certificate.json';shutil.copyfile(unitcert,out/'unit-width-certificate.json')
 counts=collections.Counter();costs=collections.Counter();sources=collections.Counter();removed=collections.Counter();total=0;hashes={}
 raw=(out/'frontier.jsonl.gz').open('wb');gz=gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=1);csvfile=(out/'frontier.csv').open('w',newline='');writer=csv.writer(csvfile);writer.writerow(['output_id','intrinsic_k','d_Z','n','N','w','r','k'])
 def emit(row,source):
  nonlocal total
  if row['n']>30:removed['length_above30']+=1;return
  q=row['intrinsic_k'];assert q not in(10,11)and 1<=q<=14 and row['d_Z']==2 and row['N']==row['w']==q+1 and row['k']==q and row['r']==1
  if 'output_words'in row:assert alternating(q,row['output_words'])
  assert 'generator_matrix_rows'in row or('logical_rows'in row and 'check_rows'in row)
  assert 'schedule'in row or row.get('schedule_certificate')=='unit-width-certificate.json'
  row=dict(row,output_sector='alternating');line=(packed(row)+'\n').encode();gz.write(line);writer.writerow([row[x]for x in('output_id','intrinsic_k','d_Z','n','N','w','r','k')]);counts[q]+=1;costs[q,row['n'],row['N'],row['w']]+=1;sources[source]+=1;total+=1;hashes.setdefault(source,hashlib.sha256()).update(line)
 for row in small:emit(row,'prior-through29-q1-8')
 for row in nine['protocols']:emit(row,'global-q9')
 with gzip.open(D/'results/intrinsic12-through31/frontier.jsonl.gz','rt')as f:
  for line in f:
   row=json.loads(line)
   if row['output_sector']!='alternating':assert row['intrinsic_k']==12;removed['q12_nonalternating']+=1;continue
   emit(row,'combined-q12')
   if total%250000==0:print(packed(dict(rows=total,source='q12')),flush=True)
 assert removed['q12_nonalternating']==99 and counts[12]==2901499
 for row in all13:emit(row,'combined-q13')
 for row in q14['frontier']:
  label=row['local_output_label'];emit(dict(row,output_id='LQ14L31_'+label,intrinsic_k=14,k=14,r=1,d_Z=2,canonicalization='finite-intrinsic14-through31-class-v1',output_identity_scope='Complete alternating intrinsic14 sector through input length31; local_output_label remains the exact prior alias.'),'finite-q14')
 gz.close();raw.close();csvfile.close();assert total==2939248 and counts[9]==316 and counts[13]==36976 and counts[14]==426 and removed['length_above30']==1
 with(out/'frontier.csv').open('rb')as src,(out/'frontier.csv.gz').open('wb')as f,gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0,compresslevel=1)as dst:shutil.copyfileobj(src,dst)
 report=dict(schema='d2-alternating30-closed-sectors-publication-v1',status='PASS',maximum_input_length=30,exact_distance=2,complete_within_stated_sectors=True,included_intrinsic_dimensions=[*range(1,10),12,13,14],excluded_intrinsic_dimensions=[10,11],output_classes=total,pareto_triples=total,intrinsic_dimensions=dict(counts),cost_distribution=[dict(intrinsic_k=q,n=n,N=N,w=w,rows=c)for(q,n,N,w),c in sorted(costs.items())],source_counts=dict(sources),source_transformed_sha256={k:v.hexdigest()for k,v in hashes.items()},removed=dict(removed),files={name:sha(out/name)for name in('frontier.jsonl.gz','frontier.csv','frontier.csv.gz','unit-width-certificate.json')},evidence=evidence,source_sha256={str(p.relative_to(D)):sha(p)for p in[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py']},identity_scope='Every existing primary ID is retained. q14 previously had only local labels: LQ14L31_ prefixes preserve those exact labels in local_output_label and remain finite-sector IDs. Existing FQ12L31/FQ13L31 scopes are not promoted. Intrinsic dimensions are invariantly disjoint.',witness_contract='Every row contains either its full physical generator matrix and literal schedule or its logical/check masks, explicit output basis and natural column order with the copied unit-width certificate. Compact unit rows reconstruct a literal schedule using the existing verified research/verification/width.py schedule function.',scope='Only closed alternating sectors q<=9,12,13,14 at cutoff30. No claim about unfinished q10/q11 or any lengths above30. The first eight dimensions are mass-saturated with all classes attaining universal N=w=q+1 at certified minimum input; q9 is independently globally certified; q12-14 reuse complete finite scope certificates and retain all earlier classes.')
 (out/'publication.json').write_text(json.dumps(report,indent=2)+'\n');print(packed(dict(status='PASS',classes=total,publication_sha256=sha(out/'publication.json'))),flush=True)
if __name__=='__main__':main()
