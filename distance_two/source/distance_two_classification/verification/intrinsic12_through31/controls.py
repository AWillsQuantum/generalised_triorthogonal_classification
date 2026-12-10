"""Independent-checker basis controls, malformed input rejection, build receipt."""
import json,random,struct,subprocess
import audit as a
H=a.HERE
def main():
 v=json.loads((a.D/'results/unit30-q12-v1/classes.jsonl').open().readline());L=v['logical_rows'];basis=v['basis_in_logical_rows'];words=v['output_words'];r=[0,*L,*basis,*words];native=H/'physical'
 def run(vals,extra=b''):
  return subprocess.run([str(native)],input=struct.pack('<30Q',*vals)+extra,capture_output=True,timeout=30).returncode
 assert run(r)==0;cases=[]
 for name,pos,value in [('dependent physical',2,r[1]),('out of range physical',1,1<<30),('dependent basis',14,r[13]),('zero basis',13,0),('out of range basis',13,4096),('wrong coefficient',25,r[25]^1),('nonzero padding',29,r[29]|(1<<63))]:
  t=r.copy();t[pos]=value;assert run(t)!=0;cases.append(name)
 assert run(r,b'x')!=0;cases.append('truncated trailing record')
 rng=random.Random(121231)
 for i in range(30):
  b=list(range(12));rng.shuffle(b);change=[1<<j for j in b]
  for _ in range(30):x,y=rng.sample(range(12),2);change[x]^=change[y]
  derived=[a.combine(basis,x)for x in change];expected=a.image(words,change);assert run([i,*L,*derived,*expected])==0
 report=dict(status='PASS',malformed_cases=cases,independent_python_random_basis_comparisons=30,source_sha256=a.sha(H/'physical.cpp'),binary_sha256=a.sha(native),control_source_sha256=a.sha(__file__),independent_algebra_source_sha256=a.sha(H/'audit.py'),compiler=subprocess.check_output(['clang++','--version'],text=True),compile_command=['clang++','-O3','-std=c++17','physical.cpp','-o','physical'])
 a.dump(H/'physical-controls-final.json',report)
if __name__=='__main__':main()
