"""Check total worker and shared reservation limits on real low-length work."""
from pathlib import Path
import json,subprocess,sys,time
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
source=BASE/'marked_layers/production-validation16'
records=[json.loads(f.read_text()) for f in source.glob('task-*-orbits.json')]
record=max(records,key=lambda x:len(x['candidates']));index=record['inputs']['task']['index']
results=[]
run_id=str(time.time_ns())
for name,workers,memory,expected in [('cpu-one',1,12,0),('memory-two',4,2,0),('memory-defer',4,1,1)]:
 output=HERE/'resource-validation'/run_id/name;output.mkdir(parents=True,exist_ok=True)
 (output/'raw-cache').symlink_to((source/'raw-cache').resolve(),target_is_directory=True)
 command=[sys.executable,'-B',str(HERE/'run.py'),str(BASE/'staged-regression-domain.json'),str(output),'--task-index',str(index),'--raw-worker',str(BASE/'marked_layers/production-build-final/raw-worker-layers'),'--tensor-worker',str(BASE/'marked_layers/production-build-final/tensor-worker-q13'),'--workers',str(workers),'--canonical-workers','4','--width-workers','4','--memory-gib',str(memory),'--chunk-size','1','--candidate-seconds','60','--chunk-seconds','120','--seconds','180']
 run=subprocess.run(command,capture_output=True,text=True,timeout=200)
 assert run.returncode==expected,(name,run.stdout,run.stderr)
 report=json.loads(next(output.glob('batched-runs/*/result.json')).read_text())
 assert report['peak_running_chunks']<=workers and report['peak_reserved_gib']<=memory
 if name=='memory-two':assert report['peak_running_chunks']==1
 if expected:assert report['deferred'] and not report['shard_complete'] and not list(output.glob('task-*-orbits.json'))
 results.append({'case':name,'exit_code':run.returncode,'peak_running_chunks':report['peak_running_chunks'],'peak_reserved_gib':report['peak_reserved_gib'],'deferred_chunks':len(report['deferred'])})
(HERE/'resource-regression.json').write_text(json.dumps({'status':'PASS','cases':results},indent=2)+'\n');print(json.dumps(results))
