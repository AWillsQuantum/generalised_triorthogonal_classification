"""Small streamed ancestry controls and coherent alteration rejection."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];D2=ROOT/'distance_two_classification'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,obj):p.write_text(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n')
base=D2/'baseline/projective_descent/validation/n16';anchor=D2/'verification/selfdual_descent/projective-chain16-q6-audit.json';worker=D2/'baseline/projective_descent/build/worker';out=HERE/'validation';out.mkdir(exist_ok=True)
def command(campaign,k,output):return[sys.executable,str(HERE/'audit.py'),str(campaign),'--anchor-audit',str(anchor),'--expected-anchor-sha256',sha(anchor),'--anchor-k','7','--minimum-k',str(k),'--expected-target-proof-sha256',sha(campaign/f'q{k:02}-ledger.proof.json'),'--native-worker',str(worker),'--expected-native-build-sha256',sha(worker.with_suffix('.build.json')),'--source-root',str(ROOT),'--physical',str(HERE/'physical'),'--expected-physical-build-sha256',sha(HERE/'physical.build.json'),'--scratch','/tmp/d2-projective-stream-audit','--output',str(output)]
r=subprocess.run(command(base,1,out/('n16-chain-'+sha(HERE/'audit.py')[:12]+'.json')),capture_output=True,text=True);assert r.returncode==0,r.stdout+r.stderr
faults=[]
for kind in ['range gap','native output hash','changed physical ledger','changed raw intrinsic','wrong incidence','missing source closure','target proof pin']:
 with tempfile.TemporaryDirectory(dir=out)as td:
  campaign=Path(td)/'campaign';shutil.copytree(base,campaign);proofpath=campaign/'q06-ledger.proof.json';proof=json.loads(proofpath.read_bytes());part=proof['parts'][0];receiptpath=campaign/part['receipt'];receipt=json.loads(receiptpath.read_bytes());args=command(campaign,6,Path(td)/'audit.json')
  if kind=='range gap':
   receipt['inputs']['start']=1;write(receiptpath,receipt);part['receipt_sha256']=sha(receiptpath)
  elif kind=='native output hash':
   path=campaign/part['output'];path.write_bytes(path.read_bytes()+b'\n')
  elif kind=='changed physical ledger':
   path=campaign/'q06-ledger.jsonl';rows=[json.loads(x)for x in path.read_text().splitlines()];rows[0]['logical_rows'][0]^=rows[0]['logical_rows'][1];path.write_text(''.join(json.dumps(x)+'\n'for x in rows));proof['ledger_sha256']=sha(path)
  elif kind=='changed raw intrinsic':
   path=campaign/'q06-raw.jsonl';rows=[json.loads(x)for x in path.read_text().splitlines()];rows[0]['intrinsic_k']+=1;path.write_text(''.join(json.dumps(x)+'\n'for x in rows));proof['raw_sha256']=sha(path)
  elif kind=='wrong incidence':proof['weighted_parent_incidence']+=3
  elif kind=='missing source closure':del proof['domain']['sources']['distance_two_classification/baseline/projective_descent/level.py']
  elif kind=='target proof pin':proof['projective_orbits']+=1
  write(proofpath,proof)
  if kind!='target proof pin':args[args.index('--expected-target-proof-sha256')+1]=sha(proofpath)
  run=subprocess.run(args,capture_output=True,text=True);assert run.returncode and not(Path(td)/'audit.json').exists(),kind
  faults.append(kind)
# Native independent physical validator rejects bad matrices itself.
for payload in ['1 2 4 8 16 32\n','0 0 0 0 0 0\n']:
 run=subprocess.run([str(HERE/'physical'),'16','6'],input=payload,text=True,capture_output=True);assert run.returncode
report=dict(passed=True,sources={name:sha(HERE/name)for name in['audit.py','physical.cpp','validate.py']},n16_complete_levels=list(range(6,0,-1)),zero_output_retained=True,empty_levels_retained=True,hostile_cases=faults,invalid_physical_rejected=True)
write(out/'audit.json',report);print(json.dumps(report))
