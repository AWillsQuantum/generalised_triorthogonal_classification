"""Independent, bounded-memory physical/source replay and SQL normalization index.

Unsupported normalizer records remain unresolved. This collector assigns no
new output names, and never converts Pareto exclusions into empty censuses.
"""
import argparse,collections,hashlib,itertools,json,pathlib,sqlite3,struct,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D=H.parents[2]
MAC_BINARY='fafd49c093a6f8afcb4479fd4262caf3b0d2236aecb3efb10b8e7eb6e9ff03e2'
DOMAIN='32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a'
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def key(q,words):return bytes([q])+struct.pack('>'+str(len(words))+'Q',*words)
def inputs(inp,m):
 domain=D/'data/rank2-maximal-seeds30.json';assert sha(domain)==m['seed_domain_sha256']==DOMAIN;groups={g['check_space_id']:g for g in read(domain)['groups']};audits={}
 for name,h in m['independent_raw_audits'].items():
  p=D/name;assert sha(p)==h;a=read(p);assert a['status']=='PASS'and a['seed_domain_sha256']==DOMAIN and a['source_sha256']==sha(D/'verification/rank2_gluing/audit_union.py');audits[a['check_space_id']]=a
 assert set(audits)==set(m['check_spaces']);linked=set();total=0
 for tag,lev in m['levels'].items():
  h=lev['check_space_id'];k=lev['k'];g=groups[h];a=audits[h];assert lev['check_rows']==g['check_rows']and lev['task']==next((t for t in g['tasks']if t['k']==k),None)
  proof=D/lev['proof_path'];raw=D/lev['raw_path'];assert sha(proof)==lev['proof_sha256']and sha(raw)==lev['raw_sha256'];p=read(proof)
  bound=next(v for v in a['levels']if v['k']==k);assert bound['proof_sha256']==lev['proof_sha256']and bound['orbits']==lev['records']==p['nonalternating_orbits']
  assert p['complete_nonalternating_projective_level']and p['inputs']['seed_domain_sha256']==DOMAIN and p['raw_sha256']==lev['raw_sha256']
  names=lev['part_tags'];streams=[];counts=[0]*len(names);weight=count=0
  try:
   for j,name in enumerate(names):
    part=m['parts'][name];assert name not in linked;linked.add(name);assert(part['level'],part['part'],part['parts'],part['k'])==(tag,j,len(names),k);file=inp/part['file'];assert sha(file)==part['sha256'];streams.append(file.open('rb'))
   with raw.open('rb')as f:
    for i,line in enumerate(f):
     value=json.loads(line);j=i%len(names);record=json.loads(streams[j].readline());assert record==dict(index=i,raw=value)
     assert(value['n'],value['r'],value['k'],value['check_rows'])==(30,2,k,g['check_rows']);weight+=value['orbit_size'];counts[j]+=1;count+=1
   assert count==lev['records']and weight==lev['weighted_nonalternating']==p['weighted_nonalternating']
   for name,f,c in zip(names,streams,counts,strict=True):assert not f.read(1)and c==m['parts'][name]['records']
  finally:
   for f in streams:f.close()
  total+=count
 assert linked==m['parts'].keys()and total==m['physical_records'];return total
def checked_chain(folder,identity,part,inp):
 receipt=read(folder/'receipt.json');assert receipt['schema']=='d2-rank2-union-normalization-part-v1'and receipt['complete']and receipt['identity']==identity
 assert read(folder/'inputs.json')==identity and sha(folder/'answers.jsonl')==receipt['output_sha256'];identity_hash=sha(folder/'inputs.json');digest=hashlib.sha256();position=0
 with inp.open('rb')as fi:
  for c in receipt['chunks']:
   data=folder/c['file'];p=data.with_suffix('.receipt.json');assert sha(data)==c['data_sha256']and sha(p)==c['receipt_sha256'];v=read(p)
   assert v['inputs']['identity_sha256']==identity_hash and v['data_sha256']==c['data_sha256']and c['start']==position==v['inputs']['start']and c['count']==v['inputs']['count']and 0<c['count']<=identity['chunk']
   raw=[json.loads(line)for line in itertools.islice(fi,c['count'])];assert len(raw)==c['count']and hashlib.sha256(b''.join(map(encode,raw))).hexdigest()==v['inputs']['records_sha256']
   with data.open('rb')as f:
    count=0
    for line in f:digest.update(line);count+=1
   assert count==c['count'];position+=count
  assert not fi.read(1)
 assert position==part['records']and digest.hexdigest()==receipt['output_sha256'];return receipt
def main():
 p=argparse.ArgumentParser();p.add_argument('input',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--input-sha256',required=True);p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--source-sha256',required=True);p.add_argument('--results',type=pathlib.Path,nargs='+',required=True);p.add_argument('--builds',type=pathlib.Path,nargs='+',required=True);p.add_argument('--allow-partial',action='store_true');a=p.parse_args();started=time.monotonic();assert __debug__ and not a.output.exists()
 assert sha(a.input/'manifest.json')==a.input_sha256 and sha(a.source/'manifest.json')==a.source_sha256;m=read(a.input/'manifest.json');sources=read(a.source/'manifest.json');assert m['schema']=='d2-rank2-union-normalization-manifest-v1'
 for name,h in sources.items():assert sha(a.source/name)==h
 assert sources['normalize.cpp']==m['normalizer_source_sha256'];allowed={v['binary_sha256']:v['build_sha256']for v in read(a.source/'binaries.json').values()};binaries={}
 for build in a.builds:
  v=read(build);native=build.with_name(build.name.removesuffix('.build.json'));b=sha(native);assert b==v['binary_sha256']and v.get('code_sha256',v.get('inputs',{}).get('source_sha256'))==sources['normalize.cpp']
  assert b==MAC_BINARY or allowed.get(b)==sha(build);binaries[b]=sha(build)
 source_records=inputs(a.input,m);print(json.dumps(dict(stage='exact_source_reconstruction',records=source_records)),flush=True)
 temp=a.output.with_name(a.output.name+'.building');assert not temp.exists();temp.mkdir(parents=True);db=sqlite3.connect(temp/'classes.sqlite');db.executescript('PRAGMA synchronous=FULL;PRAGMA journal_mode=DELETE;PRAGMA cache_size=-32768;CREATE TABLE physical(level TEXT,idx INTEGER,k INTEGER,q INTEGER,bounded INTEGER,key BLOB,quotient TEXT,basis TEXT,part TEXT,input_offset INTEGER,PRIMARY KEY(level,idx));')
 counts={};missing=[];evidence={};batch=bytearray();replay_count=0;replicas=0;payloadhash=hashlib.sha256();fallback_count=0
 def replay():
  nonlocal replay_count
  if not batch:return
  payloadhash.update(batch);r=subprocess.run([str(H/'replay')],input=batch,capture_output=True,timeout=120,check=True);n=len(batch)//376;assert r.stdout==f'{n}\n'.encode();replay_count+=n;batch.clear()
 fallback_file=(temp/'fallbacks.jsonl').open('wb')
 for tag,part in sorted(m['parts'].items()):
  folders=[root/tag for root in a.results if(root/tag/'receipt.json').exists()]
  if not folders:missing.append(tag);continue
  receipts=[];inputfile=a.input/part['file']
  for folder in folders:
   identity=read(folder/'inputs.json');assert identity['schema']=='d2-rank2-union-normalization-input-v1'and identity['manifest_sha256']==a.input_sha256 and identity['part']==tag and identity['records']==part['records']and identity['kind']=='physical'and identity['input_sha256']==part['sha256']
   assert identity['source_sha256']=={name:sources[name]for name in('stream_batch.py','algebra.py','process_control.py','normalize.cpp')}and binaries[identity['worker_sha256']]==identity['build_sha256'];receipts.append(checked_chain(folder,identity,part,inputfile))
  streams=[(folder/'answers.jsonl').open('rb')for folder in folders];bounded=[0]*len(folders);unsupported=[[]for _ in folders];total=0;offset=0;hist=collections.Counter()
  try:
   with inputfile.open('rb')as fi:
    for line in fi:
     record=json.loads(line);raw=record['raw'];idx=record['index'];assert idx==part['part']+total*part['parts'];q=raw['intrinsic_k'];k=raw['k'];Hrows=raw['check_rows'];L=raw['logical_rows'];reference=None;selected=None
     for j,stream in enumerate(streams):
      result=json.loads(stream.readline());normal=result['normalization'];qb=result['quotient_basis_in_logical_rows'];assert result['index']==idx and normal['q']==q and type(normal['bounded'])is bool
      assert len(qb)==q and len(L)==k and len(Hrows)==2 and 1<=q<=k<=12
      if normal['bounded']:
       basis=normal['basis'];words=normal['words'];assert len(basis)==q and len(words)==(q+q*(q-1)//2+q*(q-1)*(q-2)//6+63)//64;outputkey=key(q,words);bounded[j]+=1
      else:
       assert'words'not in normal and'basis'not in normal;basis=[];words=[];outputkey=None;unsupported[j].append(idx)
      science=(q,normal['bounded'],outputkey)
      if j:assert science==reference;replicas+=1
      else:reference=science;selected=(qb,basis,normal,outputkey)
      batch.extend(struct.pack('<47Q',idx,k,q,int(normal['bounded']),*Hrows,*L,*([0]*(12-k)),*qb,*([0]*(12-q)),*basis,*([0]*(12-len(basis))),*words,*([0]*(5-len(words)))))
     qb,basis,normal,outputkey=selected
     db.execute('INSERT INTO physical VALUES (?,?,?,?,?,?,?,?,?,?)',(part['level'],idx,k,q,int(normal['bounded']),outputkey,json.dumps(qb),json.dumps(basis),tag,offset))
     if not normal['bounded']:
      fallback_file.write(encode(dict(level=part['level'],index=idx,k=k,q=q,part=tag,input_offset=offset,raw=raw,quotient_basis_in_logical_rows=qb,descriptor=normal)));fallback_count+=1
     offset+=len(line);total+=1;hist[q]+=1
     if len(batch)>=376*4096:replay()
    assert all(not f.read(1)for f in streams)
  finally:
   for f in streams:f.close()
  for receipt,b,u in zip(receipts,bounded,unsupported,strict=True):assert total==receipt['records']==part['records']and b==receipt['bounded']and u==receipt['unbounded_indices']
  replay();db.commit();counts[tag]=dict(records=total,bounded=bounded[0],unbounded=len(unsupported[0]),intrinsic=dict(hist),replicas=len(folders)-1)
  evidence[tag]=[dict(folder=str(folder.resolve().relative_to(D)),receipt_sha256=sha(folder/'receipt.json'),answers_sha256=sha(folder/'answers.jsonl'),worker_sha256=receipt['identity']['worker_sha256'],build_sha256=receipt['identity']['build_sha256'])for folder,receipt in zip(folders,receipts,strict=True)]
  print(json.dumps(dict(part=tag,**counts[tag])),flush=True)
 fallback_file.close();assert a.allow_partial or not missing
 db.executescript('CREATE INDEX physical_class ON physical(key,k);CREATE INDEX physical_part ON physical(part);');db.commit();summaries=[]
 for q,n,b,c in db.execute('SELECT q,count(*),sum(bounded),count(DISTINCT key) FROM physical GROUP BY q ORDER BY q'):summaries.append(dict(q=q,physical=n,bounded=b,distinct_bounded=c))
 unique=db.execute('SELECT count(DISTINCT key) FROM physical').fetchone()[0];observed=db.execute('SELECT count(*) FROM physical').fetchone()[0];db.close()
 report=dict(schema='d2-rank2-union-independent-normalization-audit-v1',status='PASS',complete_normalization_coverage=not missing,complete_output_resolution=not missing and not fallback_count,source_physical_records=source_records,normalized_physical_records=observed,distinct_bounded_classes=unique,unresolved_fallback_records=fallback_count,missing_parts=missing,parts=counts,intrinsic_dimensions=summaries,input_manifest_sha256=a.input_sha256,source_manifest_sha256=a.source_sha256,parts_evidence=evidence,independent_physical_replays=replay_count,cross_site_scientific_comparisons=replicas,replay_payload_sha256=payloadhash.hexdigest(),database_sha256=sha(temp/'classes.sqlite'),fallbacks_sha256=sha(temp/'fallbacks.jsonl'),source_sha256={str(p.relative_to(D)):sha(p)for p in[H/'collect.py',H/'replay.cpp',H/'replay']},elapsed_seconds=time.monotonic()-started,scope='Exactly the input cohort. Every input part is replayed against its original full raw ledger; every physical matrix, intrinsic quotient and bounded normal basis is independently checked. Canonical uniqueness retains the pinned normalizer proof. Unsupported records have no assigned output identity. No full isotropic census is inferred.')
 (temp/'audit.json').write_bytes(encode(report));temp.replace(a.output);print(json.dumps(dict(status='PASS',records=observed,classes=unique,fallback=fallback_count,missing=len(missing))),flush=True)
if __name__=='__main__':main()
