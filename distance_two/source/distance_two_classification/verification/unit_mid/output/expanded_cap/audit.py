"""Gate-only total-q11 extension: old bounded keys and hostile basis controls."""
import pathlib,json,hashlib,random,subprocess,sys,time
H=pathlib.Path(__file__).resolve().parent;P=H.parent;D2=P.parents[2]
sys.path.insert(0,str(P));import collect,algebra
sha=collect.sha
source=(P/'normalize.cpp').read_text();assert (H/'normalize.cpp').read_text()==source.replace('const bool supported=set.needed<=1024;','const bool supported=set.needed <= (q==11 ? 2048U : 1024U);')
assert sha(P/'normalize.cpp')=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc'
rng=random.Random(202612092041);inputs=[];families=[]
rows=json.loads((P/'fallback-q11-targets.json').read_bytes())['records']
for r in (rows[0],rows[-1]):
 words=collect.physical_words(r['raw']['logical_rows']);start=len(inputs);inputs.append((11,words))
 for _ in range(2):inputs.append((11,algebra.image(11,words,algebra.changed(11,rng))))
 families.append((start,len(inputs)))
# Controls whose decisions/keys/bases must remain byte-for-byte compatible apart from process peak telemetry.
known=[]
for k in (10,11,12):
 path=D2/'staging/unit-mid-input-2d91eda77bdcf283'/f'k{k}-part00.jsonl'
 for line in list(path.open())[:8]:
  raw=json.loads(line)['raw'];physical,_=__import__('stream_batch').quotient(raw['logical_rows']);known.append((len(physical),collect.physical_words(physical)))
def run(binary,values):
 t=time.monotonic();p=subprocess.run([str(binary)],input=''.join(' '.join(map(str,[q,*w]))+'\n' for q,w in values),text=True,capture_output=True,check=True,timeout=240);return [json.loads(l) for l in p.stdout.splitlines()],time.monotonic()-t
answers,seconds=run(H/'normalize',inputs)
for first,last in families:
 for (q,words),v in zip(inputs[first:last],answers[first:last],strict=True):
  assert v['bounded'] and v['q']==11 and algebra.image(q,words,v['basis'])==v['words']==answers[first]['words']
old,_=run(D2/'verification/intrinsic_normalization/normalize',known);new,_=run(H/'normalize',known)
for a,b,(q,words) in zip(old,new,known,strict=True):
 assert a['bounded']
 assert {k:v for k,v in a.items() if k!='checked_bliss_peak_words'}=={k:v for k,v in b.items() if k!='checked_bliss_peak_words'}
 assert algebra.image(q,words,b['basis'])==b['words']
result=dict(schema='d2-q11-total-normalizer-extension-audit-v1',passed=True,source_sha256=sha(H/'normalize.cpp'),parent_source_sha256=sha(P/'normalize.cpp'),binary_sha256=sha(H/'normalize'),verifier_sha256=sha(__file__),fallback_basis_cases=len(inputs),unchanged_bounded_cases=len(known),fallback_seconds=seconds,results=answers,proof='The sole changed condition admits selected invariant primal sets through2048 only atq11. Everyq11 has at most2047 nonzero primals, so this is total. Selection, graph construction, canonical basis and serialization are identical; old bounded keys and everyotherdimension remain unchanged. Original q11 fallback IDs require explicit total old-ID translation before new labels are admitted.')
(H/'audit.json').write_bytes(collect.encode(result));print(json.dumps({k:v for k,v in result.items() if k!='results'}))
