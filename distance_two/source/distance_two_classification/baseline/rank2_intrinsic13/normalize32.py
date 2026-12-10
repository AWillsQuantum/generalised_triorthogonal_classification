"""Pinned existing q13 normalizer, explicit physical basis replay and unresolved fallbacks."""
import hashlib,json,os,pathlib,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rank(rows):
 pivots={}
 for x in rows:
  while x:
   bit=x.bit_length()-1
   if bit not in pivots:pivots[bit]=x;break
   x^=pivots[bit]
 return len(pivots)
def words(rows):
 bits=[]
 for c in range(len(rows)):
  bits.append(rows[c].bit_count()%2)
  bits.extend((rows[a]&rows[c]).bit_count()%2 for a in range(c))
  bits.extend((rows[a]&rows[b]&rows[c]).bit_count()%2 for a in range(c)for b in range(a+1,c))
 return[sum(bit<<i for i,bit in enumerate(bits[first:first+64]))for first in range(0,len(bits),64)]
def combine(rows,coefficients):
 value=0
 for i,row in enumerate(rows):
  if coefficients>>i&1:value^=row
 return value
def main():
 folder=D/'results/rank2-intrinsic13-seeds32';pub=read(folder/'publication.json');plan=read(H/'plan32.json');selected=[]
 assert pub['status']=='PASS'and pub['plan_sha256']==sha(H/'plan32.json')
 for group in plan['groups']:
  task=group['task'];path=folder/task['check_space_id']/'proof.json';assert sha(path)==pub['proofs'][task['check_space_id']];p=read(path)
  for ordinal,raw in enumerate(p['raw_candidates']):
   if raw['intrinsic_k']==13:selected.append(dict(task_index=task['index'],check_space_id=task['check_space_id'],orbit_ordinal=ordinal,logical_rows=raw['logical_rows'],words=words(raw['logical_rows'])))
 assert len(selected)==541
 worker=D/'verification/unit30_output/cap2048/build-local/normalize';build=read(worker.with_suffix('.build.json'));assert sha(worker)==build['binary_sha256']=='c9c8391e5dc1768af3a8f9e82edaab5b50047c02ceee607c805d8e8545a54b9d'
 source=D/'verification/unit30_output/cap2048/normalize.cpp';assert sha(source)==build['inputs']['source_sha256']=='88a42223fdebc963336b7a69c59d84e0ab90e317e3631f9d4a3d9a752e7da996'
 out=D/'results/rank2-intrinsic13-normalization32';cache=out/'chunks';cache.mkdir(parents=True,exist_ok=True);answers=[];env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 payload_all=''.join(' '.join(map(str,[13,*x['words']]))+'\n'for x in selected);payload_path=out/'tensors.txt'
 if payload_path.exists():assert payload_path.read_text()==payload_all
 else:payload_path.write_text(payload_all)
 for first in range(0,len(selected),8):
  rows=selected[first:first+8];payload=''.join(' '.join(map(str,[13,*x['words']]))+'\n'for x in rows);inputs=dict(first=first,count=len(rows),input_sha256=hashlib.sha256(payload.encode()).hexdigest(),seed_publication_sha256=sha(folder/'publication.json'),normalizer_source_sha256=sha(source),normalizer_binary_sha256=sha(worker),normalizer_build_sha256=sha(worker.with_suffix('.build.json')),runner_sha256=sha(pathlib.Path(__file__)));path=cache/f'{first:06}.json'
  if path.exists():value=read(path);assert value['inputs']==inputs
  else:
   start=time.monotonic();run=subprocess.run([str(worker)],input=payload,text=True,capture_output=True,check=True,env=env,timeout=180);result=[json.loads(line)for line in run.stdout.splitlines()];assert len(result)==len(rows)
   value=dict(inputs=inputs,records=result,seconds=time.monotonic()-start);temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,indent=2)+'\n');temporary.replace(path)
  for original,answer in zip(rows,value['records'],strict=True):
   assert answer['q']==13 and type(answer['bounded'])is bool and answer['bounded']==(answer['primal_points']<=2048)
   if answer['bounded']:
    basis=answer['basis'];assert len(basis)==rank(basis)==13 and all(type(x)is int and 0<x<2**13 for x in basis)
    assert words([combine(original['logical_rows'],x)for x in basis])==answer['words']
   else:assert 'basis'not in answer and 'words'not in answer
   answers.append(dict(**original,normalization=answer))
  print(first+len(rows),'/',len(selected),flush=True)
 classes={};fallback=[]
 for i,row in enumerate(answers):
  normal=row['normalization']
  if normal['bounded']:
   key='NQ13_'+''.join(f'{x:016x}'for x in normal['words']);classes.setdefault(key,[]).append(i)
  else:fallback.append(i)
 report=dict(schema='d2-rank2-intrinsic13-normalization-v1',status='PASS',n=32,physical_k=13,intrinsic_k=13,nonalternating_only=True,seed_publication_sha256=sha(folder/'publication.json'),source_sha256=sha(pathlib.Path(__file__)),normalizer_source_sha256=sha(source),normalizer_binary_sha256=sha(worker),normalizer_build_sha256=sha(worker.with_suffix('.build.json')),tensor_input_sha256=sha(payload_path),records=answers,bounded_classes=classes,unsupported_indices=fallback,chunk_sha256={p.name:sha(p)for p in sorted(cache.glob('*.json'))},scope='Complete normalization of the541 declared intrinsic13 seed records. Every bounded explicit basis is physically replayed. Unsupported records are unresolved; final scope/completeness requires the separate independent seed and sector audits.')
 path=out/'normalization.json';assert not path.exists();path.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='PASS',records=len(answers),bounded_classes=len(classes),unsupported=len(fallback))))
if __name__=='__main__':main()
