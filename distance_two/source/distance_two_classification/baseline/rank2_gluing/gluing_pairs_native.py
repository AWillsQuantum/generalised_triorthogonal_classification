"""Bounded cached native counterpart of the audited simultaneous pair action."""
import hashlib,json,subprocess
from pathlib import Path
from catalogues import sha,read,publish
HERE=Path(__file__).resolve().parent;WORKER=HERE/'pairs_native/pairs';CACHE=HERE/'pairs_native/cache'
def representatives(actions):
 q=len(actions[0]['quotient_basis']);assert q in(2,4,6)and all(len(a['quotient_basis'])==q for a in actions)
 tokens=[q]
 for a in actions:tokens.extend([a['quotient_image_order'],len(a['quotient_generators']),*(x for m in a['quotient_generators']for x in m)])
 payload=' '.join(map(str,tokens))+'\n';binding=dict(worker_sha256=sha(WORKER),build_sha256=sha(WORKER.with_suffix('.build.json')),input_sha256=hashlib.sha256(payload.encode()).hexdigest(),actions_sha256=hashlib.sha256(json.dumps(actions,sort_keys=True,separators=(',',':')).encode()).hexdigest())
 path=CACHE/(binding['input_sha256']+'.json')
 if path.exists():value=read(path);assert value['binding']==binding
 else:
  cp=subprocess.run([str(WORKER)],input=payload,text=True,capture_output=True,check=True,timeout=300);value=dict(binding=binding,result=json.loads(cp.stdout));publish(path,value)
 result=value['result'];assert result['q']==q and result['pair_count']==result['group_order']**2 and sum(v['labelled_pairs']for v in result['representatives'])==result['pair_count']
 return dict(result,native_cache_sha256=sha(path),native_binding=binding)
