"""Deterministic independent GL, gauge and coordinate permutation controls."""
import hashlib,json,os,pathlib,random,struct,subprocess,sys
import codec
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=pathlib.Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=False);rng=random.Random(0x21262730);env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs');worker=H/'build-v2/worker';auditor=H/'build-v2/audit';total=0;reports=[]
 for name,n in(('real30',30),('real28unsupported',28)):
  data=H/'validation-v2'/f'{name}.bin';answers=list(codec.read(H/'validation-v2'/f'{name}.fixed'));physical=data.read_bytes();selected=list(range(min(64,len(answers))));rows=[]
  for index in selected:
   logical=list(struct.unpack('>11I',physical[index*44:(index+1)*44]))
   for _ in range(128):i,j=rng.sample(range(11),2);logical[i]^=logical[j]
   for i in range(11):
    if rng.getrandbits(1):logical[i]^=(1<<n)-1
   permutation=list(range(n));rng.shuffle(permutation);logical=[sum(((r>>i)&1)<<j for i,j in enumerate(permutation))for r in logical];rows.append(logical)
  inp=out/f'{name}.bin';inp.write_bytes(b''.join(struct.pack('>11I',*r)for r in rows));dest=out/f'{name}.fixed';subprocess.run([str(worker),str(n),'11','0',str(len(rows)),str(inp),str(dest)],env=env,check=True,capture_output=True)
  fresh=list(codec.read(dest));assert len(fresh)==len(selected)
  for index,logical,record in zip(selected,rows,fresh,strict=True):
   old=answers[index];codec.replay(n,11,logical,record)
   for field in('status','intrinsic','initial_points','primal_points','colors','refinements','words'):assert old[field]==record[field],(index,field)
  audit=json.loads(subprocess.check_output([str(auditor),str(inp),str(dest)],text=True));assert audit['status']=='PASS';total+=len(rows);reports.append(dict(name=name,records=len(rows),input_sha256=sha(inp),output_sha256=sha(dest),native_replay=audit))
 (out/'audit.json').write_text(json.dumps(dict(status='PASS',records=total,cases=reports,sources={n:sha(H/n)for n in('gl_controls.py','codec.py','worker.cpp','audit.cpp')},builds={str(p):sha(p)for p in(worker.with_suffix('.build.json'),auditor.with_suffix('.build.json'))}),indent=2)+'\n');print(out/'audit.json')
if __name__=='__main__':main()
