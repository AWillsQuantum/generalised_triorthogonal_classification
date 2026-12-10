"""Hostile receipt mutations must never be admitted as completed task levels."""
import hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
D2=Path(__file__).resolve().parents[2];HERE=Path(__file__).resolve().parent
script=HERE/'audit30_levels.py';fixture=HERE/'level30-regression/raw'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
results=[]
with tempfile.TemporaryDirectory(prefix='level-fault-',dir=HERE)as td:
 root=Path(td)
 for kind in ('control','target','task','q','raw_hash','binary','rebound_census','missing_receipt'):
  raw=root/kind/'raw';shutil.copytree(fixture,raw);path=next(raw.glob('*/q03.receipt.json'));doc=json.loads(path.read_bytes());out=raw.parent/'audit.json'
  if kind=='target':doc['inputs']['target_k']-=1
  elif kind=='task':doc['inputs']['required_tasks'][0]['index']+=1
  elif kind=='q':doc['k']+=1
  elif kind=='raw_hash':doc['stdout_sha256']='0'*64
  elif kind=='binary':doc['inputs']['binary_sha256']='0'*64
  elif kind=='rebound_census':
   level=path.with_name('q03.jsonl');rows=[json.loads(l)for l in level.open()];rows[-1]['weighted_nonzero']+=1;level.write_text(''.join(json.dumps(v)+'\n'for v in rows));doc['stdout_sha256']=sha(level);doc['projective_census']=rows[-1]
  path.write_text(json.dumps(doc))
  if kind=='missing_receipt':path.unlink()
  command=[sys.executable,'-B',str(script),str(D2/'baseline/projective_intervals/domain30-wide/laptop.json'),str(raw),str(D2/'baseline/projective_intervals/capture_wide.py'),str(D2/'baseline/projective_wide/build-local/raw-projective-wide'),str(out)]
  cp=subprocess.run(command,capture_output=True,text=True,timeout=30)
  if kind in ('control','missing_receipt'):
   assert cp.returncode==0,cp.stderr;report=json.loads(out.read_bytes());assert report['verified_retained_tasks']==(2 if kind=='control'else 1)
  else:assert cp.returncode!=0 and not out.exists(),kind
  results.append(dict(case=kind,passed=True,returncode=cp.returncode))
p=HERE/'level30-fault-audit.json';assert not p.exists();p.write_text(json.dumps(dict(status='PASS',tests=results,source_sha256={str(x.relative_to(D2)):sha(x)for x in(Path(__file__),script,script.with_name('audit30_raw.py'))}),indent=2)+'\n');print(len(results),'PASS')
