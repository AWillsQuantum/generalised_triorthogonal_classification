"""One bounded original line-graph canonicalization of a new rank2 intrinsic12 output."""
import hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
D2=Path(__file__).resolve().parents[1];sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control
source=D2/'results/rank2-seed-normalized-bases.json';doc=json.loads(source.read_bytes());tag=next(t for t in sorted(doc['groups'])if t.startswith('12_'));index=doc['groups'][tag][0]['candidate'];raw=doc['raw'][index];worker=D2/'baseline/length30_31/build-local/tensor-worker-length31'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
process_control.install_handlers();start=time.monotonic();proc=process_control.start([str(worker),str(raw['k']),*map(str,raw['logical_rows'])],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True);peak=0;status='TIMEOUT';result=None
try:
 while time.monotonic()-start<120:
  try:
   stdout,stderr=proc.communicate(timeout=.5);assert proc.returncode==0,stderr;result=json.loads(stdout);status='PASS';break
  except subprocess.TimeoutExpired:
   try:rss=int(subprocess.check_output(['/bin/ps','-o','rss=','-p',str(proc.pid)],text=True).strip());peak=max(peak,rss)
   except(subprocess.CalledProcessError,ValueError):continue
   if rss>8*1024*1024:status='MEMORY_LIMIT';break
finally:
 try:os.killpg(proc.pid,signal.SIGKILL)
 except ProcessLookupError:pass
 proc.wait();process_control.finished(proc)
report=dict(status=status,source_sha256=sha(Path(__file__)),input_sha256=sha(source),candidate_index=index,normalized_key=tag,raw=raw,binary_sha256=sha(worker),build_sha256=sha(worker.with_suffix('.build.json')),result=result,elapsed_seconds=time.monotonic()-start,peak_rss_kib=peak,limit_seconds=120,limit_rss_gib=8)
p=D2/'verification/rank2_gluing/original12-pilot.json';assert not p.exists();p.write_text(json.dumps(report,indent=2)+'\n');print(status,report['elapsed_seconds'],peak)
