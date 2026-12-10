"""Independent certified <=29 alternating-q11 identity supplement; eight calls only."""
import gzip,hashlib,json,os,pathlib,subprocess,sys
D=pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0,str(D/'baseline/indexed_domain'))
from json_stream import object_events
sys.path.insert(0,str(D/'verification/rank2_gluing'))
from audit_aliases import image,shape
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
 out=pathlib.Path(__file__).resolve().parent/'audit.json';assert not out.exists();evidence={}
 def pin(name,h):
  p=D/name;assert sha(p)==h;evidence[name]=h;return p
 prior=pin('results/frontier-through29.json','dcfddb724394f0806483771a8940fcf5cc7bac8e3c6b1ab90ea8705be412cf55')
 cert=read(pin('results/through29-certification.json','c54b514507625874ac510da39246466f3384ff761747fe87636d2b06dd9e8e5d'));assert cert['status']=='PASS'and cert['complete_within_scope']
 ident=read(pin('results/unit-mid-q11-v1/identity.json','14af9562fc476da6ec7d3d555d80a807b4bb9216a02fdf1451465f87e227f08d'))
 audit=read(pin('verification/unit_mid/q11-pareto-audit.json','4966fa2ff94bab95b8e7d5920bbb207813b00e9c3d6902f24f2669ff7fb8f582'));assert audit['status']=='PASS'
 old={v['output_id']:(key,v)for key,v in ident['classes'].items()};assert len(old)==44699
 ids={};missing={};disjoint={};count=0
 for event,key,row in object_events(prior):
  if event!='item'or key!='protocols'or row['intrinsic_k']!=11:continue
  assert row['n']<=29 and row['d_Z']==2;oid=row['output_id'];words=row['output_words'];count+=1
  if oid in ids:assert ids[oid]==words
  ids[oid]=words
  if oid in old:assert old[oid][1]['output_words']==words;continue
  values=shape(11,words)
  if any(v for s,v in values.items()if len(s)<=2):disjoint[oid]=words
  else:missing[oid]=row
 assert len(ids)==count==44757 and old.keys()<=ids.keys()and len(disjoint)==50 and len(missing)==8
 worker=D/'verification/intrinsic_normalization/normalize';build=worker.with_suffix('.build.json');b=read(build)
 assert sha(worker)==b['binary_sha256']=='fafd49c093a6f8afcb4479fd4262caf3b0d2236aecb3efb10b8e7eb6e9ff03e2'
 source=pin('verification/intrinsic_normalization/normalize.cpp','79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc')
 assert b.get('code_sha256',b.get('inputs',{}).get('source_sha256'))==sha(source)
 evidence[str(worker.relative_to(D))]=sha(worker);evidence[str(build.relative_to(D))]=sha(build)
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs');added={};keys=set(ident['classes'])
 for oid,row in sorted(missing.items()):
  proc=subprocess.run([str(worker)],input=' '.join(map(str,[11,*row['output_words']]))+'\n',capture_output=True,text=True,check=True,timeout=240,env=env);v=json.loads(proc.stdout);assert v['q']==11
  if v['bounded']:
   assert image(11,row['output_words'],v['basis'])==v['words'];key='bounded-'+''.join(f'{x:016x}'for x in v['words']);assert key not in keys
  else:key='legacy-'+oid;assert oid.startswith('GQ11_')and key not in keys
  keys.add(key);added[key]=dict(output_id=oid,output_words=row['output_words'],normalization=v,prior_cost=[row[x]for x in ('n','N','w')],primary_id_preserved=True)
  print(json.dumps(dict(output_id=oid,bounded=v['bounded'])),flush=True)
 report=dict(schema='d2-unit-q11-prior-registry-independent-supplement-v1',status='PASS',maximum_prior_length=29,intrinsic_dimension=11,prior_protocols=count,prior_classes=len(ids),existing_alternating_classes=len(old),additional_alternating_classes=len(added),nonalternating_disjoint_classes=len(disjoint),complete_alternating_registry_classes=len(old)+len(added),added=added,nonalternating_disjoint_ids=sorted(disjoint),evidence=evidence,source_sha256={str(p.relative_to(D)):sha(p)for p in[pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py',D/'verification/rank2_gluing/audit_aliases.py']},scope='All certified through29 intrinsic11 primary IDs are retained: 44699 existing alternating classes plus eight explicitly normalized additions; fifty nonalternating classes are invariantly disjoint. Positive original-to-normal GL maps are independently replayed; unchanged canonicalizer establishes key completeness.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='PASS',sha256=sha(out))))
if __name__=='__main__':main()
