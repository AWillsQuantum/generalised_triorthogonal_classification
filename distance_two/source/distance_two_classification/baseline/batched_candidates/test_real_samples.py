"""Compare chunk results with direct frozen computation on six real n26 witnesses."""
import json,os,subprocess,sys,time
from pathlib import Path
from common import atomic,bindings,digest,load_staged
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
staged=BASE/'staged_production';m=load_staged(staged)
worker=BASE/'marked_layers/production-build-reviewed/tensor-worker-q13'
domain=BASE.parent/'data/tasks25-26.json';tasks=json.loads(domain.read_text())['tasks']
rawbase=BASE.parent/'results/engaging/26-unit-fast-layers-3710647c1f344b6b/raw-cache/n26-r1-a34a05dec8adf00e'
root=HERE/'real-sample-validation';root.mkdir(exist_ok=True)
batch_sources={name:digest(HERE/name) for name in ['run.py','chunk.py','common.py']}
results=[]
for k,index in [(7,298),(8,299),(9,300)]:
 task=tasks[index];level=rawbase/f'q{k:02}.jsonl';receipt,records,census=m['candidate'].load_level(level)
 assert receipt['inputs']['domain_sha256']==digest(domain)
 items=[dict(candidate_index=i,raw=records[i]) for i in [0,len(records)//2]]
 for op in ['canonical','width']:
  for item in items:
   destination=m['pipeline'].candidate_path(root/'reference',task,item['candidate_index'],op)
   m['candidate'].compute(item['raw'],receipt,op,destination,worker if op=='canonical' else None)
  payload=dict(schema='d2-validated-candidate-chunk-v1',task=task,domain_sha256=digest(domain),output=str((root/'batched').resolve()),staged_root=str(staged.resolve()),staged_sources=bindings(staged),batch_sources=batch_sources,tensor_worker=str(worker.resolve()),tensor_worker_sha256=digest(worker),raw_level_path=str(level.resolve()),level_receipt=receipt,raw_receipt_sha256=digest(level.with_suffix('.receipt.json')),operation=op,items=items)
  path=root/f'q{k:02}-{op}.json';atomic(path,payload);progress=root/f'q{k:02}-{op}-progress.json'
  before=time.monotonic();subprocess.run([sys.executable,'-B',str(HERE/'chunk.py'),str(path),'--sha256',digest(path),'--candidate-seconds','120','--progress',str(progress)],check=True,timeout=250)
  for item in items:
   a=json.loads(m['pipeline'].candidate_path(root/'reference',task,item['candidate_index'],op).read_text())
   b=json.loads(m['pipeline'].candidate_path(root/'batched',task,item['candidate_index'],op).read_text())
   for key in ['schema','inputs','result','result_sha256']:assert a[key]==b[key]
  results.append(dict(k=k,operation=op,indices=[x['candidate_index'] for x in items],chunk_wall_seconds=time.monotonic()-before,payload_bytes=path.stat().st_size,full_level_bytes=level.stat().st_size,raw_level_sha256=digest(level)))
output=dict(status='PASS',real_candidates=6,candidate_operations=12,identical_cache_inputs_and_results=True,results=results,batch_sources=batch_sources)
atomic(HERE/'real-sample-regression.json',output);print(json.dumps(output))
