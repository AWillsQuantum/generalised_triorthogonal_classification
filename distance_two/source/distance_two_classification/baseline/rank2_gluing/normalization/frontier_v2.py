"""Exact rank2 Pareto widths and primary output IDs for sealed normalized cohorts."""
import argparse,collections,gzip,hashlib,json,pathlib,sqlite3,struct,sys
import width_exact
H=pathlib.Path(__file__).resolve().parent;D=H.parents[2]
sys.path.insert(0,str(D.parent/'research/verification'));from width import schedule
sys.path.insert(0,str(D/'verification/unit30_output'));import algebra
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def combine(rows,x):
 out=0
 for i,v in enumerate(rows):
  if x>>i&1:out^=v
 return out
def inverse(rows):
 piv={};q=len(rows)
 for i,x in enumerate(rows):
  c=1<<i
  while x:
   b=x.bit_length()-1
   if b in piv:y,z=piv[b];x^=y;c^=z
   else:piv[b]=(x,c);break
 assert len(piv)==q;out=[]
 for i in range(q):
  x=1<<i;c=0
  while x:y,z=piv[x.bit_length()-1];x^=y;c^=z
  out.append(c)
 return out
def physical_words(rows):
 bits=[(rows[a]&rows[b]&rows[c]).bit_count()%2 for a,b,c in algebra.terms(len(rows))]
 return[sum(v<<j for j,v in enumerate(bits[i:i+64]))for i in range(0,len(bits),64)]
def bytekey(tag):
 q,text=tag.split('_');return bytes([int(q)])+bytes.fromhex(text)
def names(aliaspath,aliaspin):
 dictionary=D/'results/verified-named-nonalternating-28-29-31-33.json.gz';assert sha(dictionary)=='a92c141bb119f3cf08178b0de006a241d82d4052be9343f05e4b6eaf3522533e';named=json.loads(gzip.decompress(dictionary.read_bytes()));assert named['status']=='PASS';assert sha(aliaspath)==aliaspin;aliases=read(aliaspath);assert aliases['status']=='PASS';known={}
 for tag,v in named['bounded'].items():
  q=int(tag.split('_')[0]);oid=v['output_id'];text=oid.split('_')[1];words=[int(text[i:i+16],16)for i in range(0,len(text),16)];normal=[int(tag.split('_')[1][i:i+16],16)for i in range(0,len(tag.split('_')[1]),16)];assert algebra.image(q,words,v['basis'])==normal
  known[bytekey(tag)]=dict(output_id=oid,words=words,basis=v['basis'],costs=v['costs'])
 for tag,ids in aliases['normalized_classes'].items():
  assert len(ids)==1;v=aliases['records'][ids[0]];assert algebra.image(v['q'],v['words'],v['primary_to_normal_basis'])==v['normalized_words'];k=bytekey(tag)
  if k in known:
   assert known[k]['output_id']==v['output_id']and known[k]['words']==v['words'];known[k]['costs']+=v['costs']
  else:known[k]=dict(output_id=v['output_id'],words=v['words'],basis=v['primary_to_normal_basis'],costs=v['costs'])
 return known,dict(named_dictionary_sha256=sha(dictionary),n30_aliases_sha256=aliaspin)
def main():
 p=argparse.ArgumentParser();p.add_argument('--cohort',type=pathlib.Path,action='append',required=True);p.add_argument('--cohort-sha256',action='append',required=True);p.add_argument('--input',type=pathlib.Path,action='append',required=True);p.add_argument('--aliases',type=pathlib.Path,required=True);p.add_argument('--aliases-sha256',required=True);p.add_argument('--fallback-publication',type=pathlib.Path,action='append',default=[]);p.add_argument('--fallback-admission',type=pathlib.Path,action='append',default=[]);p.add_argument('--fallback-admission-sha256',action='append',default=[]);p.add_argument('--alias-admission',type=pathlib.Path,required=True);p.add_argument('--alias-admission-sha256',required=True);p.add_argument('--allow-partial',action='store_true');p.add_argument('output',type=pathlib.Path);a=p.parse_args();assert __debug__ and len(a.cohort)==len(a.cohort_sha256)==len(a.input)and not a.output.exists();known,registry_pins=names(a.aliases,a.aliases_sha256)
 assert sha(a.alias_admission)==a.alias_admission_sha256;alias_audit=read(a.alias_admission);assert alias_audit['status']=='PASS'and alias_audit['aliases_sha256']==a.aliases_sha256 and alias_audit['source_sha256']==sha(D/'verification/rank2_gluing/audit_aliases.py')
 a.cohort=[v.resolve()for v in a.cohort];a.input=[v.resolve()for v in a.input];a.fallback_publication=[v.resolve()for v in a.fallback_publication]
 dbs=[];manifests=[];evidence={};all_h=set();seen_levels=set();covered_dimensions=collections.defaultdict(set);missing=0;unresolved=0
 for i,(folder,pin,inp)in enumerate(zip(a.cohort,a.cohort_sha256,a.input,strict=True)):
  assert sha(folder/'audit.json')==pin;v=read(folder/'audit.json');assert v['status']=='PASS'and sha(folder/'classes.sqlite')==v['database_sha256']and sha(inp/'manifest.json')==v['input_manifest_sha256'];m=read(inp/'manifest.json');assert not(seen_levels&set(m['levels']));seen_levels.update(m['levels']);all_h.update(m['check_spaces']);manifests.append(m);dbs.append(sqlite3.connect('file:'+str((folder/'classes.sqlite').resolve())+'?mode=ro',uri=True));missing+=len(v['missing_parts']);unresolved+=v['unresolved_fallback_records'];evidence[str(folder.relative_to(D))]=dict(audit_sha256=pin,database_sha256=v['database_sha256'],input_manifest_sha256=v['input_manifest_sha256'])
  for name,h in v['source_sha256'].items():assert sha(D/name)==h
  for lev in m['levels'].values():covered_dimensions[lev['check_space_id']].add(lev['k'])
 fallback={};fallback_evidence={};admitted_publications={};admission_evidence={}
 assert len(a.fallback_admission)==len(a.fallback_admission_sha256)
 for path,pin in zip(a.fallback_admission,a.fallback_admission_sha256,strict=True):
  assert sha(path)==pin;proof=read(path);assert proof['status']=='PASS'and proof['source_sha256']==sha(D/'verification/rank2_gluing/audit_fallbacks.py');admitted_publications.update(proof['publication_pins']);admission_evidence[str(path.resolve().relative_to(D))]=pin
 for path in a.fallback_publication:
  assert admitted_publications[str(path.relative_to(D))]==sha(path);f=read(path);assert f['status']=='PASS';fallback_evidence[str(path.relative_to(D))]=sha(path)
  for r in f['records']:
   cache=path.parent/'cache'/r['cache'];assert sha(cache)==r['cache_sha256'];v=read(cache);result=v['result'];assert result['output_words']==r['output_words']and result['witness']['basis_in_logical_rows']==r['basis_in_logical_rows'];key=(r['level'],r['index'])
   if key in fallback:assert fallback[key]['output_id']==r['output_id']
   else:fallback[key]=dict(r,raw=dict(n=30,r=2,k=v['inputs']['k'],check_rows=v['inputs']['check_rows'],logical_rows=v['inputs']['logical_rows'],intrinsic_k=11))
 keys={};fallback_groups=collections.defaultdict(list)
 for i,db in enumerate(dbs):
  for key,k in db.execute('SELECT key,min(k) FROM physical WHERE bounded=1 GROUP BY key'):keys[key]=min(k,keys.get(key,k))
  for lev,idx,k,q in db.execute('SELECT level,idx,k,q FROM physical WHERE bounded=0'):
   if(lev,idx)not in fallback:continue
   r=fallback[lev,idx];assert q==11 and r['raw']['k']==k;fallback_groups[r['output_id']].append((i,lev,idx,r))
 resolved_fallback=sum(len(v)for v in fallback_groups.values());assert resolved_fallback<=unresolved
 domain=read(D/'data/rank2-maximal-seeds30.json');assert sha(D/'data/rank2-maximal-seeds30.json')=='32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a';expected_h={g['check_space_id']for g in domain['groups']};assert all_h<=expected_h
 missing_levels={h:sorted(set(range(4,13))-covered_dimensions[h])for h in sorted(expected_h)if set(range(4,13))-covered_dimensions[h]}
 complete=not missing and resolved_fallback==unresolved and not missing_levels
 assert a.allow_partial or complete
 a.output.mkdir(parents=True);rawfiles={};filehashes={};source_reads=0
 def original(i,part,offset,idx):
  nonlocal source_reads
  p=a.input[i]/manifests[i]['parts'][part]['file']
  if p not in filehashes:assert sha(p)==manifests[i]['parts'][part]['sha256'];filehashes[p]=sha(p)
  if p not in rawfiles:
   if len(rawfiles)>=32:first=next(iter(rawfiles));rawfiles.pop(first).close()
   rawfiles[p]=p.open('rb')
  f=rawfiles[p];f.seek(offset);v=json.loads(f.readline());assert v['index']==idx;source_reads+=1;return v['raw']
 output_ids=set();counts=collections.Counter();global_dominated=0;row_count=0
 output_file=(a.output/'frontier.json.gz').open('wb');compressed=gzip.GzipFile(filename='',mode='wb',fileobj=output_file,mtime=0,compresslevel=1);compressed.write(b'{"protocols":[')
 def emit(row):
  nonlocal row_count
  if row_count:compressed.write(b',')
  compressed.write(encode(row).rstrip(b'\n'));row_count+=1
 for number,(key,kmin)in enumerate(sorted(keys.items())):
  q=key[0];normal=list(struct.unpack('>'+str((len(key)-1)//8)+'Q',key[1:]));selected=None
  for i,db in enumerate(dbs):
   for lev,idx,k,q2,qb,nb,part,offset in db.execute('SELECT level,idx,k,q,quotient,basis,part,input_offset FROM physical WHERE key=? AND k=? ORDER BY level,idx',(key,kmin)):
    assert q2==q;raw=original(i,part,offset,idx);v=width_exact.exact(30,raw['check_rows'],raw['logical_rows']);candidate=(v['w'],i,lev,idx,raw,json.loads(qb),json.loads(nb),v)
    if selected is None or candidate[:4]<selected[:4]:selected=candidate
    if v['w']==kmin+1:break
   if selected is not None and selected[0]==kmin+1:break
  assert selected is not None;w,i,lev,idx,raw,qb,nb,width=selected;physical_basis=[combine(qb,b)for b in nb];prior=known.get(key)
  if prior:oid=prior['output_id'];words=prior['words'];basis=[combine(physical_basis,v)for v in inverse(prior['basis'])];scheme='explicit-preserved-original-output-basis-v1'
  else:oid=f'NQ{q}_'+''.join(f'{x:016x}'for x in normal);words=normal;basis=physical_basis;scheme='intrinsic-spanning-graph-1024-v1'
  assert oid not in output_ids;output_ids.add(oid);assert physical_words([combine(raw['logical_rows'],v)for v in basis])==words
  matrix=[format(v,'030b')[::-1]for v in raw['logical_rows']+raw['check_rows']];s=schedule(matrix,kmin,width['order_1based']);assert s['width']==w
  dominated=prior is not None and any(n<=30 and N<=kmin+2 and z<=w and(n<30 or N<kmin+2 or z<w)for n,N,z in prior['costs']);global_dominated+=dominated
  emit(dict(raw,kind='candidate',output_id=oid,output_words=words,canonicalization=scheme,basis_in_logical_rows=basis,N=kmin+2,w=w,generator_matrix_rows=matrix,schedule=s,width_proof=width,normalized_key=key.hex(),source_cohort=i,source_level=lev,source_index=idx,dominated_by_verified_existing_cost=dominated));counts[q]+=1
  if(number+1)%10000==0:print(json.dumps(dict(bounded_classes=number+1,source_witnesses=source_reads)),flush=True)
 for oid,records in sorted(fallback_groups.items()):
  kmin=min(v[3]['raw']['k']for v in records);best=None
  for i,lev,idx,r in records:
   if r['raw']['k']!=kmin:continue
   data=dbs[i].execute('SELECT part,input_offset FROM physical WHERE level=? AND idx=?',(lev,idx)).fetchone();raw=original(i,*data,idx);assert raw['logical_rows']==r['raw']['logical_rows']and raw['check_rows']==r['raw']['check_rows'];v=width_exact.exact(30,raw['check_rows'],raw['logical_rows']);item=(v['w'],i,lev,idx,raw,r,v)
   if best is None or item[:4]<best[:4]:best=item
   if v['w']==kmin+1:break
  w,i,lev,idx,raw,r,width=best;basis=r['basis_in_logical_rows'];assert physical_words([combine(raw['logical_rows'],v)for v in basis])==r['output_words'];assert oid not in output_ids;output_ids.add(oid);matrix=[format(v,'030b')[::-1]for v in raw['logical_rows']+raw['check_rows']];s=schedule(matrix,kmin,width['order_1based']);assert s['width']==w
  emit(dict(raw,kind='candidate',output_id=oid,output_words=r['output_words'],canonicalization='explicit-original-pairing-graph-basis-v1',basis_in_logical_rows=basis,N=kmin+2,w=w,generator_matrix_rows=matrix,schedule=s,width_proof=width,source_cohort=i,source_level=lev,source_index=idx));counts[11]+=1
 for f in rawfiles.values():f.close()
 for p,h in filehashes.items():assert sha(p)==h
 for db in dbs:db.close()
 doc=dict(schema='d2-n30-rank2-nonalternating-frontier-v1',status='PASS',complete_all_nonalternating_rank2=complete,complete_output_resolution=not missing and resolved_fallback==unresolved,check_spaces=sorted(all_h),exact_distance=2,n=30,check_rank=2,minimised_costs=['n','N','w'],output_equivalence='CNOT+S',output_classes=row_count,intrinsic_dimensions=dict(counts),unresolved_fallback_records=unresolved-resolved_fallback,missing_normalization_parts=missing,missing_logical_levels=missing_levels,globally_dominated_bounded_rows=global_dominated,cohort_evidence=evidence,fallback_evidence=fallback_evidence,registry_pins=registry_pins,alias_admission_sha256=a.alias_admission_sha256,fallback_admission_evidence=admission_evidence,source_sha256={str(p.relative_to(D.parent)):sha(p)for p in[pathlib.Path(__file__).resolve(),H/'width_exact.py',H/'WIDTH_THEOREM.md',D.parent/'research/verification/width.py',D/'verification/unit30_output/algebra.py',D/'verification/rank2_gluing/audit_aliases.py',D/'verification/rank2_gluing/audit_fallbacks.py']},scope='Minimum physical k dominates all higher physical k for equal output within rank2. Exact minimum width at that k is obtained by the proved fibre-shortening criterion. Alternating rank2 outputs and excluded check domains require their separate complete theorem certificates before a whole-rank2 statement.')
 compressed.write(b']')
 for name,value in sorted(doc.items()):compressed.write(b','+json.dumps(name).encode()+b':'+encode(value).rstrip(b'\n'))
 compressed.write(b'}\n');compressed.close();output_file.close()
 report=dict(doc,frontier_sha256=sha(a.output/'frontier.json.gz'));(a.output/'publication.json').write_bytes(encode(report));print(json.dumps(dict(status='PASS',classes=row_count,complete=complete,unresolved=doc['unresolved_fallback_records'])),flush=True)
if __name__=='__main__':main()
