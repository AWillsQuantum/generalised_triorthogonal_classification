"""Independent threshold-only q13 extension and adversarial basis replay controls."""
from pathlib import Path
import json,os,random,resource,subprocess,sys,time
H=Path(__file__).resolve().parent;P=H.parent;D=P.parents[1];sys.path.insert(0,str(P));import algebra,collect,stream_batch
sha=collect.sha;read=collect.read;encode=collect.encode
parent=(P/'normalize.cpp').read_text();assert (H/'normalize.cpp').read_text()==parent.replace('const bool supported=set.needed<=1024;','const bool supported=set.needed <= (q==13 ? 2048U : 1024U);')
assert sha(P/'normalize.cpp')=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc'
raw=[json.loads(s)for s in (D/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-raw.jsonl').open()];raw.pop();answers=[]
for path in sorted((D/'results/perlmutter/unit30-normalization-796d1c76d33b39c8').glob('k13-part*/answers.jsonl')):answers.extend(map(json.loads,path.open()))
chosen=[]
for v in answers:
 x=v['normalization']
 if not x['bounded'] and x['q']==13 and x['primal_points']<=2048 and x['primal_points']not in {s['normalization']['primal_points']for s in chosen}:chosen.append(v)
 if len(chosen)==2:break
assert len(chosen)==2;rng=random.Random(202612091216);values=[];families=[]
for v in chosen:
 words=collect.physical_words(raw[v['index']]['logical_rows']);first=len(values);values.append((13,words))
 for _ in range(2):values.append((13,algebra.image(13,words,algebra.changed(13,rng))))
 families.append((first,len(values)))
controls=[]
for v in answers:
 if v['normalization']['bounded'] and len(controls)<8:controls.append((13,collect.physical_words(raw[v['index']]['logical_rows'])))
for k in(10,11,12):
 path=D/'staging/unit-mid-input-2d91eda77bdcf283'/f'k{k}-part00.jsonl'
 for line in list(path.open())[:4]:
  physical,_=stream_batch.quotient(json.loads(line)['raw']['logical_rows']);controls.append((len(physical),collect.physical_words(physical)))
env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
def run(worker,records):
 t=time.monotonic();p=subprocess.run([str(worker)],input=''.join(' '.join(map(str,[q,*w]))+'\n'for q,w in records),text=True,capture_output=True,check=True,timeout=240,env=env);return [json.loads(s)for s in p.stdout.splitlines()],time.monotonic()-t
new=H/'build-local/normalize';before=resource.getrusage(resource.RUSAGE_CHILDREN);result,seconds=run(new,values)
for first,stop in families:
 for(q,words),v in zip(values[first:stop],result[first:stop],strict=True):assert v['bounded'] and algebra.image(q,words,v['basis'])==v['words']==result[first]['words']
a,_=run(D/'verification/intrinsic_normalization/normalize',controls);b,_=run(new,controls)
for(q,words),old,fresh in zip(controls,a,b,strict=True):
 assert old['bounded'];assert {k:v for k,v in old.items()if k!='checked_bliss_peak_words'}=={k:v for k,v in fresh.items()if k!='checked_bliss_peak_words'};assert algebra.image(q,words,fresh['basis'])==fresh['words']
report=dict(schema='d2-q13-cap2048-normalizer-extension-audit-v1',passed=True,source_sha256=sha(H/'normalize.cpp'),parent_source_sha256=sha(P/'normalize.cpp'),build_sha256=sha(new.with_suffix('.build.json')),binary_sha256=sha(new),verifier_sha256=sha(__file__),inputs=values,answers=result,fallback_basis_cases=len(values),unchanged_bounded_cases=len(controls),fallback_seconds=seconds,maximum_child_rss_bytes=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,proof='Only the final supported-size predicate changes, and only for intrinsic13. The entire invariant selection, graph, canonical basis and serialization are unchanged. Therefore all old bounded keys remain identical. Newly admitted invariant classes are globally exact and disjoint from prior bounded classes; >2048 remains explicit fallback. All issued IDs require the separate total old-ID bridge before adoption.')
out=H/'audit.json';assert not out.exists();out.write_bytes(encode(report));print(json.dumps({k:v for k,v in report.items()if k not in('inputs','answers')}))
