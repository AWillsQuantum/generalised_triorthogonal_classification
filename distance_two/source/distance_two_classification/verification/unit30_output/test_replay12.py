"""Adversarial independent controls for the streaming physical/basis verifier."""
import hashlib,json,pathlib,subprocess,time
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def line(r,a):
 n=a['normalization'];values=[r['index'],int(n['bounded'])]+r['raw']['logical_rows']+a['quotient_basis_in_logical_rows']
 if n['bounded']:values+=n['basis']+n['words']
 return ' '.join(map(str,values))+'\n'
def main():
 binary=H/'replay12';source=H/'replay12.cpp'; build={'schema':'d2-independent-physical-replay12-build-v1','source_sha256':sha(source),'binary_sha256':sha(binary),'compiler':subprocess.check_output(['c++','--version'],text=True).splitlines()[0],'command':['c++','-std=c++17','-O3',str(source),'-o',str(binary)]};(H/'replay12.build.json').write_text(json.dumps(build,sort_keys=True)+'\n')
 lines=[]
 for p in sorted((H/'input12-stream/pilot').glob('k12-pilot*.jsonl')):
  answers=D/'results/perlmutter/unit30-q12-pilot-c5ad1b46968adcba'/p.stem/'answers.jsonl'
  for r,a in zip(p.open(),answers.open(),strict=True):lines.append(line(json.loads(r),json.loads(a)))
 start=time.monotonic();r=subprocess.run([str(binary)],input=''.join(lines),text=True,capture_output=True,check=True);assert r.stdout.strip()==f'{len(lines)} {len(lines)}';elapsed=time.monotonic()-start
 good=lines[0].split();faults={}
 for name,index,value in [('high_physical_bit',2,str(1<<30)),('physical_duplicate',3,good[2]),('quotient_zero',14,'0'),('quotient_duplicate',15,good[14]),('canonical_zero',26,'0'),('canonical_duplicate',27,good[26]),('tensor_word',38,str(int(good[38])^1)),('tensor_padding',42,str(int(good[42])^(1<<63))),('nonboolean_bounded',1,'2')]:
  bad=good.copy();bad[index]=value;t=subprocess.run([str(binary)],input=' '.join(bad)+'\n',text=True,capture_output=True);assert t.returncode!=0,(name,t.stdout);faults[name]=t.stderr.strip()
 for name,bad in [('trailing_data',lines[0].strip()+' 0\n'),('truncated', ' '.join(good[:-1])+'\n')]:
  t=subprocess.run([str(binary)],input=bad,text=True,capture_output=True);assert t.returncode!=0;faults[name]=t.stderr.strip()
 # The unbounded branch still independently proves exact intrinsic rank12.
 t=subprocess.run([str(binary)],input=' '.join([good[0],'0']+good[2:26])+'\n',text=True,capture_output=True,check=True);assert t.stdout=='1 0\n'
 out={'schema':'d2-independent-physical-replay12-controls-v1','status':'PASS','records':len(lines),'native_seconds':elapsed,'rejected_faults':faults,'source_sha256':sha(source),'binary_sha256':sha(binary),'build_sha256':sha(H/'replay12.build.json'),'test_sha256':sha(pathlib.Path(__file__))};(H/'replay12-controls.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
