"""Scheduling-only continuation of a pinned native target batch with per-target locks."""
import concurrent.futures,fcntl,hashlib,importlib.util,json,os,pathlib,sys,time
H=pathlib.Path(__file__).resolve().parent
source,inputs,binary,output=map(pathlib.Path,sys.argv[1:])
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
expected=json.loads((H/'parent.json').read_bytes());assert sha(source)==expected['driver_sha256'] and sha(inputs)==expected['input_sha256']
assert os.environ.get('SLURM_JOB_ID') and os.environ.get('SLURM_STEP_ID') and int(os.environ['SLURM_CPUS_PER_TASK'])>=64
output.mkdir(parents=True,exist_ok=True);locks=output/'target-locks';locks.mkdir(exist_ok=True)
whole=(output/'resume-wrapper.lock').open('a');fcntl.flock(whole,fcntl.LOCK_EX|fcntl.LOCK_NB)
sys.path.insert(0,str(source.parent));spec=importlib.util.spec_from_file_location('frozen_target_batch',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
Original=concurrent.futures.ThreadPoolExecutor
class LockedPool(Original):
 def __init__(self,*args,**kwargs):super().__init__(max_workers=32)
 def map(self,fn,iterable,*args,**kwargs):
  def locked(record):
   with (locks/(str(record['index'])+'.lock')).open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    return fn(record)
  return super().map(locked,iterable,*args,**kwargs)
module.concurrent.futures.ThreadPoolExecutor=LockedPool
identity=dict(schema='d2-target-batch-locked-execution-v1',job_id=os.environ['SLURM_JOB_ID'],step=os.environ['SLURM_STEP_ID'],wrapper_sha256=sha(__file__),wrapped_driver_sha256=sha(source),input_sha256=sha(inputs),max_native_workers=32,physical_output_directory=str(output),semantics='Only executor concurrency and per-target advisory locking change; pinned driver/native inputs, canonicalization, basis replay and scientific cache identity are unchanged.')
log=output/('locked-execution-'+os.environ['SLURM_JOB_ID']+'.json');log.write_text(json.dumps(identity,sort_keys=True)+'\n')
sys.argv=[str(source),str(inputs),str(binary),str(output)];start=time.monotonic();module.main()
identity.update(complete=True,elapsed_seconds=time.monotonic()-start,canonical_execution_receipt_sha256=sha(output/('execution-'+os.environ['SLURM_JOB_ID']+'.json')));log.write_text(json.dumps(identity,sort_keys=True)+'\n')
