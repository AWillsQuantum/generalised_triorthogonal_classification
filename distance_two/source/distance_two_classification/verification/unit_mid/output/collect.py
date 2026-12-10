"""Independently replay and index exact unit-mid normalizations, never resolve fallbacks implicitly.

The SQL table is derived evidence. Full physical inputs, normalization answers,
externally pinned manifests, and exact explicit basis replays remain authority.
"""
import argparse,collections,hashlib,itertools,json,pathlib,sqlite3,struct
H=pathlib.Path(__file__).resolve().parent
# Independent low-pivot elimination and direct physical parity evaluation.
def rank(vs):
 p={}
 for x in vs:
  while x:
   b=(x&-x).bit_length()-1
   if b not in p:p[b]=x;break
   x^=p[b]
 return len(p)
def combine(vs,x):
 ans=0
 for i,v in enumerate(vs):
  if x>>i&1:ans^=v
 return ans
def terms(q):
 for c in range(q):
  yield c,c,c
  for a in range(c):yield a,a,c
  for a in range(c):
   for b in range(a+1,c):yield a,b,c

def physical_words(rows):
 value=0
 for i,(a,b,c) in enumerate(terms(len(rows))):value|=((rows[a]&rows[b]&rows[c]).bit_count()%2)<<i
 return [(value>>i)&((1<<64)-1) for i in range(0,len(list(terms(len(rows)))),64)]
def physical_intrinsic(rows):
 pairs=list(itertools.combinations_with_replacement(range(len(rows)),2))
 return rank(sum(((v&rows[a]&rows[b]).bit_count()%2)<<j for j,(a,b) in enumerate(pairs)) for v in rows)
def abstract_image(q,words,basis):
 assert len(words)==(len(list(terms(q)))+63)//64
 t={}
 for i,abc in enumerate(terms(q)):
  if words[i//64]>>(i%64)&1:
   for x in itertools.permutations(abc):t[x]=1
   if len(set(abc))==2:
    a,c=sorted(set(abc))
    for x in itertools.permutations((a,c,c)):t[x]=1
 value=0
 for i,(a,b,c) in enumerate(terms(q)):
  bit=0
  for x,y,z in t:
   bit^=((basis[a]>>x)&(basis[b]>>y)&(basis[c]>>z))&1
  value|=bit<<i
 return [(value>>i)&((1<<64)-1) for i in range(0,len(list(terms(q))),64)]
def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def key(q,words):return bytes([q])+b''.join(struct.pack('>Q',v) for v in words)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=pathlib.Path);p.add_argument('output',type=pathlib.Path)
 p.add_argument('--input-sha256',required=True);p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--source-sha256',required=True)
 p.add_argument('--results',type=pathlib.Path,nargs='+',required=True);p.add_argument('--builds',type=pathlib.Path,nargs='+',required=True);p.add_argument('--allow-partial',action='store_true')
 a=p.parse_args();assert __debug__ and not a.output.exists();assert sha(a.input/'manifest.json')==a.input_sha256 and sha(a.source/'manifest.json')==a.source_sha256
 manifest=read(a.input/'manifest.json');sources=read(a.source/'manifest.json')
 for f,h in sources.items():assert sha(a.source/f)==h
 assert sources['normalize.cpp']==manifest['normalizer_source_sha256']
 assert sha(a.input/'registry.json')==manifest['registry_sha256']
 binaries={}
 for f in a.builds:
  build=read(f);binary=f.with_name(f.name.removesuffix('.build.json'));assert sha(binary)==build['binary_sha256']
  assert build.get('code_sha256',build.get('inputs',{}).get('source_sha256'))==sources['normalize.cpp']
  binaries[build['binary_sha256']]=sha(f)
 temporary=a.output.with_name(a.output.name+'.building');assert not temporary.exists();temporary.mkdir(parents=True)
 db=sqlite3.connect(temporary/'classes.sqlite');db.executescript('''PRAGMA synchronous=FULL;PRAGMA journal_mode=DELETE;PRAGMA cache_size=-16384;
 CREATE TABLE physical(k INTEGER,idx INTEGER,q INTEGER,bounded INTEGER,key BLOB,basis TEXT,part TEXT,PRIMARY KEY(k,idx));
 CREATE INDEX physical_key ON physical(key);
 CREATE TABLE registry(id TEXT PRIMARY KEY,q INTEGER,bounded INTEGER,key BLOB,words TEXT,basis TEXT);
 CREATE INDEX registry_key ON registry(key);
 ''')
 evidence={};missing=[];counts={};fallback=[]
 for tag,part in sorted(manifest['parts'].items()):
  found=[root/tag for root in a.results if (root/tag/'receipt.json').exists()]
  if not found:missing.append(tag);continue
  folder=found[0];receipt=read(folder/'receipt.json');identity=receipt['identity'];inputfile=a.input/part['file']
  assert all(sha(f/'receipt.json')==sha(folder/'receipt.json') and sha(f/'answers.jsonl')==sha(folder/'answers.jsonl') for f in found)
  assert receipt['schema']=='d2-unit-mid-normalization-part-v1' and receipt['complete']
  assert identity['manifest_sha256']==a.input_sha256 and identity['part']==tag and identity['records']==part['records']
  assert identity['input_sha256']==sha(inputfile)==part['sha256'] and identity['kind']==part['kind']
  assert identity['source_sha256']=={f:sources[f] for f in ('stream_batch.py','algebra.py','process_control.py','normalize.cpp')}
  assert binaries[identity['worker_sha256']]==identity['build_sha256']
  assert read(folder/'inputs.json')==identity and sha(folder/'answers.jsonl')==receipt['output_sha256']
  concatenation=hashlib.sha256();position=0
  with inputfile.open() as inputs:
   for chunk in receipt['chunks']:
    f=folder/chunk['file'];r=f.with_suffix('.receipt.json');assert sha(f)==chunk['data_sha256'] and sha(r)==chunk['receipt_sha256']
    check=read(r);assert check['inputs']['identity_sha256']==sha(folder/'inputs.json') and check['data_sha256']==sha(f)
    assert chunk['start']==position and check['inputs']['start']==position and check['inputs']['count']==chunk['count']
    assert 0<chunk['count']<=identity['chunk'];position+=chunk['count']
    rows=[json.loads(line) for line in itertools.islice(inputs,chunk['count'])];assert len(rows)==chunk['count']
    assert hashlib.sha256(b''.join(encode(row) for row in rows)).hexdigest()==check['inputs']['records_sha256']
    with f.open('rb') as stream:
     lines=0
     for line in stream:concatenation.update(line);lines+=1
    assert lines==chunk['count']
   assert not inputs.read(1)
  assert position==part['records'] and concatenation.hexdigest()==receipt['output_sha256']
  total=bounded=0;unbounded=[];previous=-1;intrinsic=collections.Counter()
  with inputfile.open() as fi,(folder/'answers.jsonl').open() as fo:
   for left,right in itertools.zip_longest(fi,fo):
    assert left is not None and right is not None
    record=json.loads(left);result=json.loads(right);normal=result['normalization'];idx=record['index'];q=normal['q']
    assert idx>previous and result['index']==idx;previous=idx;total+=1;intrinsic[q]+=1
    qb=result['quotient_basis_in_logical_rows']
    if part['kind']=='physical':
     raw=record['raw'];k=raw['k'];rows=raw['logical_rows'];unit=(1<<28)-1
     assert raw['n']==28 and raw['r']==1 and raw['check_rows']==[unit] and len(rows)==k==part['k'] and k in (10,11,12)
     assert all(isinstance(v,int) and 0<=v<1<<28 for v in rows)
     assert q==raw['intrinsic_k']==physical_intrinsic(rows) and rank(rows+[unit])==k+1
     assert all(v.bit_count()%2==0 for v in rows) and all((v&w).bit_count()%2==0 for v in rows for w in rows)
     assert len({sum(((v>>j)&1)<<i for i,v in enumerate(rows)) for j in range(28)})==28
     assert raw['d_Z']==2 and raw['error_coefficient']==378
     assert len(qb)==q and rank(qb)==q and all(0<v<1<<k for v in qb)
     quotient=[combine(rows,v) for v in qb];assert physical_intrinsic(quotient)==q
    else:
     assert q==record['q'] and qb is None;quotient=None
    if normal['bounded']:
     basis=normal['basis'];assert len(basis)==q and rank(basis)==q and all(0<v<1<<q for v in basis)
     replay=physical_words([combine(quotient,v) for v in basis]) if quotient is not None else abstract_image(q,record['words'],basis)
     assert replay==normal['words'];outputkey=key(q,replay);bounded+=1
    else:
     assert q>=11 and 'words' not in normal and 'basis' not in normal;outputkey=None;basis=None;unbounded.append(idx)
     fallback.append(dict(part=tag,index=idx,q=q,kind=part['kind'],physical_k=part.get('k'),output_id=record.get('output_id'),descriptor=normal))
    if part['kind']=='physical':db.execute('INSERT INTO physical VALUES (?,?,?,?,?,?,?)',(k,idx,q,int(normal['bounded']),outputkey,json.dumps(basis),tag))
    else:db.execute('INSERT INTO registry VALUES (?,?,?,?,?,?)',(record['output_id'],q,int(normal['bounded']),outputkey,json.dumps(record['words']),json.dumps(basis)))
  assert total==receipt['records']==part['records'] and bounded==receipt['bounded'] and unbounded==receipt['unbounded_indices']
  db.commit();counts[tag]=dict(records=total,bounded=bounded,unbounded=total-bounded,intrinsic=dict(intrinsic))
  evidence[tag]=dict(receipt_sha256=sha(folder/'receipt.json'),answer_sha256=sha(folder/'answers.jsonl'),worker_sha256=identity['worker_sha256'],build_sha256=identity['build_sha256'])
  print(json.dumps(dict(part=tag,**counts[tag])),flush=True)
 assert a.allow_partial or not missing
 collisions=db.execute('SELECT hex(key),count(*) FROM registry WHERE bounded=1 GROUP BY key HAVING count(*)>1').fetchall();assert not collisions,collisions
 summaries={}
 for k in (10,11,12):
  n,b=db.execute('SELECT count(*),sum(bounded) FROM physical WHERE k=?',(k,)).fetchone()
  classes=db.execute('SELECT count(DISTINCT key) FROM physical WHERE k=? AND bounded=1',(k,)).fetchone()[0]
  known=db.execute('SELECT count(DISTINCT p.key) FROM physical p JOIN registry r ON p.key=r.key WHERE p.k=?',(k,)).fetchone()[0]
  summaries[k]=dict(physical=n,bounded=b or 0,distinct_bounded=classes,known_classes=known,new_bounded_classes=classes-known)
 db.close();(temporary/'fallbacks.json').write_bytes(encode(fallback))
 report=dict(schema='d2-unit-mid-independent-normalization-audit-v1',passed=True,complete_normalization_coverage=not missing,complete_output_resolution=not missing and not fallback,missing_parts=missing,parts=counts,levels=summaries,input_manifest_sha256=a.input_sha256,source_manifest_sha256=a.source_sha256,verifier_sha256=sha(__file__),database_sha256=sha(temporary/'classes.sqlite'),fallbacks_sha256=sha(temporary/'fallbacks.json'),parts_evidence=evidence,scope='Bounded keys are globally exact under the pinned invariant normalizer. Every physical and abstract canonical basis is independently replayed. Unbounded records remain unresolved; this audit does not fabricate output identities or full isotropic counts.')
 (temporary/'audit.json').write_bytes(encode(report));temporary.replace(a.output);print(json.dumps(dict(levels=summaries,missing=len(missing),unbounded=len(fallback))))
if __name__=='__main__':main()
