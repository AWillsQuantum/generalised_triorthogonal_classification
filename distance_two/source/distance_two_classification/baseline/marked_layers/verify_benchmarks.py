"""Compare complete raw witnesses up to the original full marked-code graph."""
from pathlib import Path
import json,os,subprocess,hashlib
HERE=Path(__file__).resolve().parent
env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
checks=[]
for n in [22,24]:
 files=[HERE/f'benchmark-n{n}-{tag}.jsonl' for tag in ['full','layers']]
 if not all(p.exists() for p in files):continue
 if n==24:
  baseline=[json.loads(x) for x in files[0].read_text().splitlines()]
  if baseline[-1]['kind']!='census' or baseline[-1]['k']!=11:
   files[0]=HERE.parent/'exact-performance/n24-unit-raw.jsonl'
 levels=[];sizes=[]
 for p in files:
  records=[json.loads(x) for x in p.read_text().splitlines()]
  if not records or records[-1]['kind']!='census':raise RuntimeError('Incomplete level ledger')
  candidates=[x for x in records if x['kind']=='raw_candidate']
  inputs=''.join(' '.join(map(str,[c['n'],c['r'],c['k'],*c['check_rows'],*c['logical_rows']]))+'\n' for c in candidates)
  run=subprocess.run([str(HERE/'audit-layers'),'records'],input=inputs,text=True,capture_output=True,check=True,env=env)
  canon=[json.loads(x) for x in run.stdout.splitlines()]
  if len(canon)!=len(candidates):raise RuntimeError('Record count differs')
  signature={}
  for c,d in zip(candidates,canon):
   key=tuple(d['full_key'])
   if key in signature:raise RuntimeError('Duplicate marked-code orbit')
   signature[key]={k:c[k] for k in ['n','r','k','intrinsic_k','d_Z','error_coefficient','orbit_size']}
   sizes.append({k:d[k] for k in ['full_word_vertices','selected_word_vertices','selected_incidence_edges']})
  levels.append(signature)
 if levels[0]!=levels[1]:raise RuntimeError('Original canonical-orbit candidate records differ')
 checks.append({'n':n,'candidate_orbits_per_worker':len(levels[0]),'status':'PASS','old_graph_recanonicalization':True,'matching_fields':['n','r','k','intrinsic_k','d_Z','error_coefficient','orbit_size'],'full_word_vertices_sum':sum(x['full_word_vertices'] for x in sizes),'selected_word_vertices_sum':sum(x['selected_word_vertices'] for x in sizes),'input_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}})
result={'status':'PASS','cases':checks,'audit_binary_sha256':hashlib.sha256((HERE/'audit-layers').read_bytes()).hexdigest()}
(HERE/'benchmark-verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
