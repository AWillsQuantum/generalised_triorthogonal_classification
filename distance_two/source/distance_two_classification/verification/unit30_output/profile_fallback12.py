"""Exact invariant partition of q12 residuals; tied buckets require positive maps."""
import argparse,collections,hashlib,itertools,json,pathlib,random,subprocess
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
MANIFEST='93703cafd8a372187e78f07c48f3b2a4513a2011cf38fb807180a971060f2d1f'
REUSE='3709bb5e01ad456f0d5db1d1b6d76f7a94ad08a9c5e471486df2c49e59ea41ca'
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);p.add_argument('--results',type=pathlib.Path,required=True);p.add_argument('--allow-partial',action='store_true');a=p.parse_args();assert not a.output.exists()
 inputdir=H/'input12-stream/full';manifest=read(inputdir/'manifest.json');assert sha(inputdir/'manifest.json')==MANIFEST and sha(H/'registry12-reuse.json')==REUSE
 reuse=read(H/'registry12-reuse.json');records=[];evidence={};missing=[];physical_count=0
 for tag,part in sorted(manifest['parts'].items()):
  if part['kind']!='physical':continue
  folder=a.results/tag;rfile=folder/'receipt.json'
  if not rfile.exists():missing.append(tag);continue
  receipt=read(rfile);assert receipt['complete'] and receipt['identity']['manifest_sha256']==MANIFEST and receipt['identity']['part']==tag and receipt['records']==part['records'];physical_count+=part['records']
  if not receipt['unbounded_indices']:continue
  wanted=set(receipt['unbounded_indices']);assert len(wanted)==len(receipt['unbounded_indices'])
  fi=inputdir/part['file'];fo=folder/'answers.jsonl';assert sha(fi)==part['sha256'] and sha(fo)==receipt['output_sha256'];evidence[tag]=dict(receipt_sha256=sha(rfile),answers_sha256=sha(fo),input_sha256=sha(fi))
  found=set()
  for x,y in itertools.zip_longest(fi.open(),fo.open()):
   assert x is not None and y is not None;r= json.loads(x);v=json.loads(y);assert r['index']==v['index']
   if r['index']not in wanted:assert v['normalization']['bounded'];continue
   raw=r['raw'];assert not v['normalization']['bounded'] and v['normalization']['q']==raw['intrinsic_k']==12 and len(raw['logical_rows'])==12
   records.append(dict(kind='physical',index=r['index'],part=tag,words=collect.physical_words(raw['logical_rows']),physical_rows=raw['logical_rows']));found.add(r['index'])
  assert found==wanted
 for oid,item in reuse['records'].items():
  if not item['bounded']:records.append(dict(kind='prior',output_id=oid,words=item['record']['words']))
 assert a.allow_partial or not missing
 native=D/'verification/intrinsic_normalization/descriptor';build=read(native.with_suffix('.build.json'));assert sha(native)==build['hashes']['descriptor']
 payload=''.join(' '.join(map(str,[12,*r['words']]))+'\n'for r in records)
 proc=subprocess.run([str(native.resolve())],input=payload,text=True,capture_output=True,check=True,timeout=600);reports=list(map(json.loads,proc.stdout.splitlines()));assert len(reports)==len(records)
 groups=collections.defaultdict(list);descriptors={}
 for record,report in zip(records,reports,strict=True):
  assert not report['bounded'] and report['primal_points']>1024
  key=hashlib.sha256(encode([12,report['descriptor']])).hexdigest();assert key not in descriptors or descriptors[key]==report['descriptor'];descriptors[key]=report['descriptor'];groups[key].append(record)
 # Independent nontrivial coordinate changes check descriptor invariance.
 chosen=list(range(0,len(records),max(1,len(records)//24)))[:24];probe=[]
 for i in chosen:
  b=[1<<j for j in range(12)];rng=random.Random(6012+i)
  for _ in range(48):x,y=rng.sample(range(12),2);b[x]^=b[y]
  probe.append(collect.abstract_image(12,records[i]['words'],b))
 test=subprocess.run([str(native.resolve())],input=''.join(' '.join(map(str,[12,*w]))+'\n'for w in probe),text=True,capture_output=True,check=True,timeout=120)
 assert list(map(json.loads,test.stdout.splitlines()))==[reports[i]for i in chosen]
 out=dict(schema='d2-unit30-q12-fallback-descriptor-profile-v1',passed=True,complete_physical_part_coverage=not missing,missing_parts=missing,canonicalized_physical=physical_count,physical_fallbacks=sum(r['kind']=='physical'for r in records),prior_fallbacks=sum(r['kind']=='prior'for r in records),records=len(records),random_basis_replays=len(chosen),groups=dict(groups),descriptors=descriptors,part_evidence=evidence,input_manifest_sha256=MANIFEST,registry_reuse_sha256=REUSE,evidence={str(p.relative_to(D)):sha(p)for p in [H/'profile_fallback12.py',H/'collect.py',native,native.with_suffix('.build.json'),D/'verification/intrinsic_normalization/descriptor.cpp',D/'verification/intrinsic_normalization/normalize.cpp']},scope='Full descriptor inequalities are GL-invariant separators; equal descriptor buckets remain unresolved until explicit invertible-basis maps are replayed. Final finite-sector admission also requires complete normalization and independently audited physical domain.')
 a.output.write_bytes(encode(out));print(json.dumps(dict(records=len(records),groups=len(groups),bucket_sizes=dict(collections.Counter(map(len,groups.values()))),complete=not missing,sha256=sha(a.output))))
if __name__=='__main__':main()
