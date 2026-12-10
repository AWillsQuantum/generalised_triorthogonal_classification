"""Preserve original n30 output IDs by exact explicit bounded-normalizer maps."""
import argparse,collections,concurrent.futures,gzip,hashlib,json,os,pathlib,subprocess,sys
H=pathlib.Path(__file__).resolve().parent;D=H.parents[2]
sys.path.insert(0,str(D/'verification/unit30_output'));import algebra as independent
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def condition(q,words):
 diagonal=pair=False;bit=0
 for c in range(q):
  diagonal|=bool(words[bit//64]>>(bit%64)&1);bit+=1
  for _ in range(c):pair|=bool(words[bit//64]>>(bit%64)&1);bit+=1
  bit+=c*(c-1)//2
 assert len(words)==(bit+63)//64 and words[-1]>>(bit%64 or 64)==0
 return not diagonal and pair
def targets():
 evidence={};classes={};counts=collections.Counter()
 def pin(p,h=None):
  value=sha(p);assert h is None or value==h;evidence[str(p.relative_to(D))]=value;return read(p)
 coveragepath=D/'results/n30-ranks3-through8-coverage.json';coverage=pin(coveragepath);assert coverage['status']=='PASS'and coverage['complete_within_stated_scope']
 publications=[(D/name,h)for name,h in coverage['evidence'].items()if '/publication' in name]
 low=D/'verification/projective_nonunit/bridge30-rank2-k6-independent-audit.json';audit=pin(low);assert audit['passed'];publications.append((D/'results/laptop/projective30-rank2-k6-resolved/publication-d5b4ec23c788598c.json',audit['publication_sha256']))
 def add(row,source):
  q=row['intrinsic_k'];words=row['output_words'];counts['all_candidates']+=1
  if not condition(q,words):counts['invariant_disjoint_candidates']+=1;return
  oid=row['output_id'];cost=[row['n'],row['N'],row['w']]
  if oid in classes:assert(classes[oid]['q'],classes[oid]['words'])==(q,words)
  else:classes[oid]=dict(output_id=oid,q=q,words=words,representative_source=source,costs=[])
  if cost not in classes[oid]['costs']:classes[oid]['costs'].append(cost)
  counts['relevant_candidates']+=1
 for path,h in publications:
  pub=pin(path,h);assert pub['status']=='PASS';files={int(p.stem.rsplit('-',1)[1]):p for p in path.parent.glob('*task-*.json')}
  for idx,record in pub['receipts'].items():
   digest=record['sha256']if isinstance(record,dict)else record[0];count=record['candidates']if isinstance(record,dict)else record[1];p=files[int(idx)];v=pin(p,digest);assert len(v['candidates'])==count
   for row in v['candidates']:add(row,str(p.relative_to(D)))
  print(json.dumps(dict(publication=str(path.relative_to(D)),original_classes=len(classes),**counts)),flush=True)
 nonalt=D/'results/rank2-intrinsic12-v1/frontier.json';cert=pin(D/'results/rank2-intrinsic12-v1/certification-source-closed.json');frontier=pin(nonalt,cert['frontier_sha256'])
 for row in frontier['protocols']:add(row,str(nonalt.relative_to(D)))
 targetpath=D/'baseline/rank2_anchors/fallback11-targets.json';targetdoc=pin(targetpath);old=pin(D/'results/rank2-q11-fallback-anchors-local-v2/publication.json');assert old['status']=='PASS'and old['identity']['targets_sha256']==sha(targetpath)
 for idx,h in old['receipts'].items():
  p=D/'results/rank2-q11-fallback-anchors-local-v2'/f'anchor-{int(idx):04}.json';r=pin(p,h);raw=r['target']['raw'];add(dict(raw,output_id=r['output_id'],output_words=r['result']['output_words'],N=raw['k']+2,w=raw['k']+1),str(p.relative_to(D)))
 for v in classes.values():v['costs'].sort()
 return dict(schema='d2-original-n30-rank2-relevant-alias-targets-v1',status='PASS',classes=classes,counts=dict(counts),evidence=evidence,source_sha256=sha(__file__),scope='All original covered n30 r>=3 and low-k r2 receipt classes with zero diagonal and nonzero repeated-index bilinear form, plus published q12 and q11 rank2 original anchors. Other tensor sectors are invariantly disjoint from rank2 nonalternating outputs.')
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);p.add_argument('--workers',type=int,default=2);p.add_argument('--prepare-only',action='store_true');a=p.parse_args();assert __debug__ and 1<=a.workers<=4;a.output.mkdir(parents=True,exist_ok=True);targetfile=a.output/'targets.json'
 if targetfile.exists():doc=read(targetfile);assert doc['source_sha256']==sha(__file__)
 else:doc=targets();targetfile.write_bytes(encode(doc))
 if a.prepare_only:print(len(doc['classes']));return
 worker=D/'verification/intrinsic_normalization/normalize';build=worker.with_suffix('.build.json');info=read(build);assert sha(worker)==info['binary_sha256']=='fafd49c093a6f8afcb4479fd4262caf3b0d2236aecb3efb10b8e7eb6e9ff03e2'and info.get('code_sha256',info.get('inputs',{}).get('source_sha256'))==sha(H/'normalize.cpp')
 identity=dict(binary_sha256=sha(worker),build_sha256=sha(build),normalizer_source_sha256=sha(H/'normalize.cpp'));cache=a.output/'cache';cache.mkdir(exist_ok=True);env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 def one(item):
  oid,v=item;binding=dict(q=v['q'],words=v['words'],identity=identity);digest=hashlib.sha256(encode(binding)).hexdigest();path=cache/(digest+'.json')
  if path.exists():record=read(path);assert record['inputs']==binding;r=record['result']
  else:
   proc=subprocess.run([str(worker)],input=' '.join(map(str,[v['q'],*v['words']]))+'\n',capture_output=True,text=True,timeout=180,env=env,check=True);r=json.loads(proc.stdout);assert r['q']==v['q']
  if r['bounded']:assert independent.image(v['q'],v['words'],r['basis'])==r['words']
  else:assert 'words'not in r and'basis'not in r
  if not path.exists():path.write_bytes(encode(dict(inputs=binding,result=r)))
  return oid,dict(v,bounded=r['bounded'],normalized_words=r.get('words'),primary_to_normal_basis=r.get('basis'),cache_sha256=sha(path),cache=path.name)
 records={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  iterator=iter(sorted(doc['classes'].items()))
  while batch:=list(itertools_islice(iterator,2*a.workers)):
   for oid,v in pool.map(one,batch):records[oid]=v
   if len(records)%100==0:print(json.dumps(dict(normalized=len(records),total=len(doc['classes']))),flush=True)
 groups={};unbounded=[]
 for oid,v in records.items():
  if v['bounded']:
   tag=str(v['q'])+'_'+''.join(f'{x:016x}'for x in v['normalized_words']);groups.setdefault(tag,[]).append(oid)
  else:unbounded.append(oid)
 report=dict(schema='d2-original-n30-rank2-relevant-aliases-v1',status='PASS',targets_sha256=sha(targetfile),records=records,normalized_classes=groups,unsupported_original_ids=unbounded,identity=identity,source_sha256={str(p.relative_to(D)):sha(p)for p in[pathlib.Path(__file__).resolve(),D/'verification/unit30_output/algebra.py',H/'normalize.cpp']},scope='Original primary IDs are preserved; all supported original-to-normal bases are explicitly replayed. Unsupported originals retain their original IDs and require positive maps or original canonicalization for comparison.')
 out=a.output/'aliases.json';assert not out.exists();out.write_bytes(encode(report));print(json.dumps(dict(status='PASS',original_ids=len(records),bounded_classes=len(groups),unsupported=len(unbounded))),flush=True)
def itertools_islice(iterator,n):
 import itertools
 return itertools.islice(iterator,n)
if __name__=='__main__':main()
