"""Fresh native, codec and checkpoint integrity controls."""
import hashlib,json,os,pathlib,shutil,struct,subprocess,sys,time
import codec
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 out=pathlib.Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=False)
 worker=H/'build-v2/worker';audit=H/'build-v2/audit';env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 data=H/'validation-v2/real30.bin';fixed=H/'validation-v2/real30.fixed';passed=[]
 def rejected(name,command):
  p=subprocess.run(list(map(str,command)),env=env,text=True,capture_output=True,timeout=15);assert p.returncode!=0,name;passed.append(name)
 # Every byte class critical to replay, with coherent file length retained.
 original=fixed.read_bytes()
 for name,offset in [('magic',0),('header_padding',63),('index',64),('status',72),('rank',73),('reserved',83),('key',84),('basis',116),('record_padding',143)]:
  b=bytearray(original);b[offset]^=1;p=out/(name+'.fixed');p.write_bytes(b);rejected(name,[audit,data,p])
  try:list(codec.read(p))
  except (AssertionError,struct.error):pass
  else:
   # A changed valid invertible basis or coefficient needs physical replay.
   records=list(codec.read(p));rows=list(struct.unpack('>11I',data.read_bytes()[:44]));
   try:codec.replay(30,11,rows,records[0])
   except AssertionError:pass
   else:raise AssertionError('Python accepted '+name)
 short=out/'short.fixed';short.write_bytes(original[:-1]);rejected('truncation',[audit,data,short])
 bad=out/'physical.bin';b=bytearray(data.read_bytes());b[:4]=(1<<31).to_bytes(4,'big');bad.write_bytes(b);rejected('physical_mask',[worker,30,11,0,1,bad,out/'bad.bin'])
 rejected('interval',[worker,30,11,1024,1,data,out/'interval.bin'])
 rejected('existing_output',[worker,30,11,0,1,data,fixed])
 # Eight ranges, two workers; exact read-only resume and nonzero first/count.
 plan=H/'pilot-plan.json';campaign=out/'campaign';command=[sys.executable,'-B',H/'run.py','--plan',plan,'--plan-sha256',sha(plan),'--input',data,'--worker',worker,'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',audit,'--audit-build-sha256',sha(audit.with_suffix('.build.json')),'--output',campaign,'--workers','2','--local-no-address-cap','--seconds','30']
 subprocess.run(list(map(str,command)),env=env,check=True,capture_output=True);before={p.name:sha(p)for p in(campaign/'chunks').glob('*.json')};subprocess.run(list(map(str,command)),env=env,check=True,capture_output=True);assert before=={p.name:sha(p)for p in(campaign/'chunks').glob('*.json')};passed.append('exact_resume')
 for i in range(8):
  records=list(codec.read(campaign/'chunks'/f'{i:09d}.bin',(30,11,i*128,128)))
  assert b''.join(codec.RECORD.pack(rec['index'],rec['status'],rec['intrinsic'],rec['initial_points'],rec['primal_points'],rec['colors'],rec['refinements'],0,*rec['words'],*rec['basis'],bytes(6))for rec in records)==original[64+i*128*80:64+(i+1)*128*80]
 passed.append('exact_interval_concatenation')
 wrong=command[:];wrong[wrong.index('--plan-sha256')+1]='0'*64;rejected('wrong_external_plan',wrong)
 path=campaign/'chunks/000000000.bin';b=bytearray(path.read_bytes());b[84]^=1;path.write_bytes(b);receipt=campaign/'chunks/000000000.json';r=json.loads(receipt.read_bytes());r['data_sha256']=sha(path);receipt.write_text(json.dumps(r));rejected('coherent_checkpoint_key_tamper',command)
 target=out/'audit.json';target.write_text(json.dumps(dict(status='PASS',controls=passed,sources={x:sha(H/x)for x in('faults.py','codec.py','worker.cpp','audit.cpp','run.py','plan.py','resource_exec.py','process_control.py')},builds={str(p):sha(p)for p in(worker.with_suffix('.build.json'),audit.with_suffix('.build.json'))}),indent=2)+'\n');print(target,sha(target))
if __name__=='__main__':main()
