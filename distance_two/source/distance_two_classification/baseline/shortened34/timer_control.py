"""Hostile pipe-holding grandchild controls for the exact stream timer path."""
import hashlib,json,os,pathlib,signal,subprocess,sys,threading,time
import run
H=pathlib.Path(__file__).resolve().parent
def main():
 dest=pathlib.Path(sys.argv[1]);assert not dest.exists();controls=[]
 for leader_ignores in(False,True):
  code='import os,signal,time\n'+('signal.signal(signal.SIGTERM,signal.SIG_IGN)\n'if leader_ignores else'')+'''pid=os.fork()
if pid==0:
 signal.signal(signal.SIGTERM,signal.SIG_IGN)
 while True:time.sleep(1)
print(pid,flush=True)
while True:time.sleep(1)
'''
  p=run.process_control.start([sys.executable,'-c',code],stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True);child=int(p.stdout.readline());start=time.monotonic();timer=threading.Timer(.1,lambda:run.stop(p));timer.start();assert p.stdout.readline()==b'';timer.join();assert time.monotonic()-start<2
  for _ in range(100):
   ps=subprocess.run(['ps','-o','stat=','-p',str(child)],capture_output=True,text=True).stdout.strip()
   if not ps or ps.startswith('Z'):break
   time.sleep(.01)
  else:raise AssertionError('Pipe-holding descendant survived')
  controls.append(dict(leader_ignores_sigterm=leader_ignores,pipe_eof=True,descendant_terminated=True,seconds=time.monotonic()-start))
 report=dict(status='PASS',controls=controls,sources={n:hashlib.sha256((H/n).read_bytes()).hexdigest()for n in('run.py','process_control.py','resource_exec.py','timer_control.py')});dest.write_text(json.dumps(report,indent=2)+'\n');print(dest)
if __name__=='__main__':main()
