"""Move only the remaining owned q12 step27 process tree to physical CPUs120..127."""
import hashlib,json,os,pathlib,time
assert os.environ['SLURM_JOB_ID']=='62910019';needle=b'/source/unit30-normalization-efdb5fc534b2c963/controller.py';cpus=set(range(120,128));records={}
for attempt in range(3):
 processes={};roots=[]
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   cmd=(p/'cmdline').read_bytes();stat=(p/'stat').read_text().rsplit(')',1)[1].split();processes[int(p.name)]=int(stat[1])
   if needle in cmd:
    env=(p/'environ').read_bytes().split(b'\0');assert b'SLURM_JOB_ID=62910019'in env and b'SLURM_STEP_ID=27'in env;roots.append(int(p.name))
  except (FileNotFoundError,PermissionError,ProcessLookupError):continue
 if not roots:break
 assert len(roots)==1,roots
 owned=set(roots)
 while True:
  new={pid for pid,parent in processes.items()if parent in owned}|owned
  if new==owned:break
  owned=new
 for pid in sorted(owned):
  try:
   for p in (pathlib.Path('/proc')/str(pid)/'task').iterdir():
    tid=int(p.name)
    try:
     before=sorted(os.sched_getaffinity(tid));os.sched_setaffinity(tid,cpus);after=sorted(os.sched_getaffinity(tid));assert after==sorted(cpus);records.setdefault(str(tid),dict(pid=pid,before=before,after=after))
    except ProcessLookupError:pass
  except FileNotFoundError:pass
 time.sleep(.1)
print(json.dumps(dict(schema='d2-owned-q12-affinity-adjustment-v1',target_step='62910019.27',helper_step=os.environ['SLURM_STEP_ID'],root_pids=roots,threads=records,source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),released_physical_cpus=list(range(96,120)),retained_physical_cpus=sorted(cpus)),sort_keys=True))
