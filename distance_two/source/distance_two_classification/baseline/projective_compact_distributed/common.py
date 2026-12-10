"""Source-bound distributed exact-set contracts; no new code enumeration."""
import hashlib,importlib.util,json,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
FROZEN=HERE.parent/'projective_compact'
sys.path.insert(0,str(FROZEN))
import core
sha=core.sha;packed=core.packed;publish=core.publish;budget=core.budget
def source_hashes():
 return{str(p.relative_to(HERE.parent)):sha(p)for p in[HERE/'common.py',HERE/'leaf.py',HERE/'stream.cpp',HERE/'build.py',FROZEN/'core.py',FROZEN/'compact.cpp']}
def context(a):
 index,campaign,identity,old=core.context(a)
 identity=dict(schema='d2-distributed-compact-identity-v1',original=identity,sources=source_hashes(),record_bytes=4*(index['k']+3)+16,representative_rule=core.REPRESENTATIVE)
 return index,campaign,identity,old
def worker_identity(path,pin,independent=False):
 receipt=path.with_suffix('.build.json')
 if sha(receipt)!=pin:raise ValueError('Caller-pinned native build changed')
 value=json.loads(receipt.read_bytes())
 if value['binary_sha256']!=sha(path):raise ValueError('Native binary changed')
 if not independent:
  expected={str(p.relative_to(HERE.parent)):sha(p)for p in(HERE/'stream.cpp',HERE/'build.py',FROZEN/'compact.cpp')}
  if value['schema']!='d2-distributed-compact-build-v1'or value['inputs']['sources']!=expected:raise ValueError('Wrong merger source closure')
 return dict(binary_sha256=sha(path),build_sha256=pin)
def run(old,command,deadline):
 budget(deadline);p=old.process_control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
 try:
  out,err=p.communicate(timeout=max(.01,deadline-time.monotonic()))
  if p.returncode:raise ValueError('Distributed exact worker failed: '+err.decode(errors='replace')[-4096:])
  budget(deadline);return json.loads(out)
 finally:old.stop(p);old.process_control.finished(p)
def arguments(p):
 core.common_arguments(p);p.add_argument('--worker',type=Path,required=True);p.add_argument('--build-sha256',required=True)
 p.add_argument('--audit-worker',type=Path,required=True);p.add_argument('--audit-build-sha256',required=True)
 p.add_argument('--scratch',type=Path,required=True);p.add_argument('--maximum-temporary-gib',type=int,default=8)
