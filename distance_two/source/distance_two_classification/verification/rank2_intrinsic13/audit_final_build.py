"""Bind the dependency-complete rebuild to every already replayed proof map."""
import hashlib,json,os,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 a=json.loads((D/'results/rank2-intrinsic13-normalization32/normalization.json').read_bytes());des=json.loads((H/'kernel-descriptor-complete.json').read_bytes());maps=json.loads((H/'positive-maps-v2.json').read_bytes());audit=json.loads((H/'output-audit.json').read_bytes());env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 for name in('kernel-general13','positive-equivalence'):
  b=json.loads((H/'build-final'/f'{name}.build.json').read_bytes());assert sha(H/'build-final'/name)==b['binary_sha256'];assert all(sha(H/f)==v for f,v in b['sources'].items())
 def run(name,words):
  p=subprocess.run([str(H/'build-final'/name)],input='\n'.join('13 '+' '.join(map(str,x))for x in words)+'\n',text=True,capture_output=True,env=env,check=True,timeout=60);return list(map(json.loads,p.stdout.splitlines()))
 words=[a['records'][i]['words']for i in des['indices']];out=run('kernel-general13',words);assert out==des['records']
 controls=audit['random_gl_controls'];out=run('kernel-general13',[x['words']for x in controls])
 for x,before in zip(out,des['records'],strict=True):assert x['descriptor']==before['descriptor']
 pairs=[]
 for m in maps['records']:pairs.extend(a['records'][i]['words']for i in m['pair'])
 out=run('positive-equivalence',pairs);assert out==[x['result']for x in maps['records']]
 pairs=[]
 for c in controls:pairs.extend([a['records'][c['index']]['words'],c['words']])
 out=run('positive-equivalence',pairs);assert out==[x['positive_map']for x in controls]
 result=dict(schema='d2-nonalternating13-final-build-replay-v1',status='PASS',same_original_descriptors=31,same_random_gl_descriptors=31,same_positive_maps=48,source_sha256=sha(H/'audit_final_build.py'),evidence={str(p.relative_to(D)):sha(p)for p in(H/'output-audit.json',H/'build-final/kernel-general13.build.json',H/'build-final/positive-equivalence.build.json',H/'kernel-descriptor-complete.json',H/'positive-maps-v2.json')})
 p=H/'final-build-audit.json';assert not p.exists();p.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
