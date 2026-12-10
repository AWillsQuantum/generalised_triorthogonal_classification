"""Controls for indexed native outputs, provenance, and modular partitioning."""
import hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
sys.path.insert(0,str(HERE));from common import sha,source_hashes
PYTHON=sys.executable
PRODUCER=D2/'baseline/projective_descent';MANIFEST=sha(PRODUCER/'production-source-manifest.json');WORKER=PRODUCER/'build/worker'
OUT=HERE/'validation/final-v1';OUT.mkdir(parents=True,exist_ok=True)
BASE=[PYTHON,str(HERE/'run.py')]

def invoke(command,passed=True):
 run=subprocess.run(command,capture_output=True,text=True)
 if (run.returncode==0)!=passed:raise AssertionError(run.stdout+run.stderr)
 return run

parent=PRODUCER/'validation/n16/q07-ledger.jsonl';index=OUT/'n16-index.json'
invoke([PYTHON,str(HERE/'index.py'),str(parent),str(index),'--producer',str(PRODUCER),'--producer-manifest-sha256',MANIFEST,'--validator',str(D2/'baseline/projective_disk/build/physical'),'--validator-source',str(D2/'baseline/projective_disk'),'--chunk','1'])
args=[str(index),str(parent),str(OUT/'n16'),'--expected-index-sha256',sha(index),'--producer',str(PRODUCER),'--producer-manifest-sha256',MANIFEST,'--worker',str(WORKER),'--workers','2','--seconds','30']
for shard in range(2):invoke(BASE+args+['--shards','2','--shard',str(shard)])
expected={tuple(x['key']):x for x in map(json.loads,(PRODUCER/'validation/n16/q06-ledger.jsonl').read_text().splitlines())}
found={}
for path in sorted((OUT/'n16/q06-parts').glob('*.jsonl')):
 for row in map(json.loads,path.read_text().splitlines()):
  if row['kind']=='projective_orbit':
   key=tuple(row['key']);assert key in expected and row['orbit_size']==expected[key]['orbit_size'];found[key]=row
assert set(found)==set(expected)
# Reuse must retain exact native bytes, even with a different shard arrangement.
before={p.name:sha(p)for p in(OUT/'n16/q06-parts').glob('*')};invoke(BASE+args);assert before=={p.name:sha(p)for p in(OUT/'n16/q06-parts').glob('*')}
faults=[]
bad=args.copy();bad[bad.index('--expected-index-sha256')+1]='0'*64;invoke(BASE+bad,False);faults.append('changed index digest')
invoke(BASE+args+['--shards','2','--shard','-1'],False);faults.append('negative shard')
with tempfile.TemporaryDirectory(dir=OUT)as directory:
 directory=Path(directory);changed=directory/parent.name;shutil.copyfile(parent,changed);shutil.copyfile(parent.with_suffix('.proof.json'),changed.with_suffix('.proof.json'))
 body=changed.read_bytes();changed.write_bytes(b'['+body[1:]);bad=args.copy();bad[1]=str(changed);invoke(BASE+bad,False);faults.append('selected parent bytes')
 receipt=next((OUT/'n16/q06-parts').glob('*.receipt.json'));original=receipt.read_bytes();obj=json.loads(original);obj['output_sha256']='0'*64;receipt.write_text(json.dumps(obj))
 try:invoke(BASE+args,False)
 finally:receipt.write_bytes(original)
 faults.append('native receipt digest')
# n26 larger pilot agrees with every existing complete canonical flag and weight.
reference={tuple(row['key']):row for row in map(json.loads,(PRODUCER/'validation/n26-final/q09-ledger.jsonl').read_text().splitlines())}
checked=0
for path in(HERE/'validation/n26/q09-parts').glob('*.jsonl'):
 for row in map(json.loads,path.read_text().splitlines()):
  if row['kind']=='projective_orbit':
   old=reference[tuple(row['key'])];assert row['orbit_size']==old['orbit_size']and row['automorphism_order']==old['automorphism_order'];checked+=1
assert checked==3044
report=dict(passed=True,sources=source_hashes(),validator_sha256=sha(D2/'baseline/projective_disk/build/physical'),native_sha256=sha(WORKER),n16_full_child_keys=len(found),n26_pilot_child_records=checked,faults=faults,shard_union=True,exact_resume_bytes=True)
(OUT/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
