"""Check relocation and interruption without changing the frozen merge."""
import argparse,hashlib,json,os,shutil,signal,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 producer=HERE.parent/'projective_descent';source=HERE/'validation/final-v1/n26-q9';campaign=a.output/'campaign';shutil.copytree(source,campaign)
 for name in ['q09-ledger.jsonl','q09-raw.jsonl','q09-ledger.proof.json']:(campaign/name).unlink()
 scratch_before=sha(campaign/'q09-dedup.sqlite');local=a.output/'local';local.mkdir()
 command=[sys.executable,'-B',str(HERE/'local_merge.py'),'--continuation',str(HERE/'continue.py'),'--continuation-sha256',sha(HERE/'continue.py'),'--local-root',str(local),'--','merge','26','9',str(campaign),'--producer',str(producer),'--producer-manifest-sha256',sha(producer/'production-source-manifest.json'),'--parent',str(campaign/'q10-ledger.jsonl'),'--worker',str(producer/'build/worker'),'--validator',str(HERE/'build/physical'),'--seconds','300']
 with(a.output/'interrupted.log').open('wb')as log:
  child=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT);time.sleep(0.7);child.send_signal(signal.SIGTERM);code=child.wait(timeout=10)
 assert code and not(campaign/'q09-ledger.proof.json').exists()
 assert sha(campaign/'q09-dedup.sqlite')==scratch_before
 assert not list(local.iterdir())and not list(campaign.glob('*.copying-*'))
 with(a.output/'complete.log').open('wb')as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=30)
 for name in['q09-ledger.jsonl','q09-raw.jsonl','q09-ledger.proof.json']:
  assert(campaign/name).read_bytes()==(source/name).read_bytes(),name
 assert not list(local.iterdir())
 result=dict(passed=True,scope='Filesystem-only wrapper: interrupted checkpoint preserved, private temporary directory cleaned, exact immutable outputs on resume',
   sources={p.name:sha(p)for p in[HERE/'local_merge.py',HERE/'continue.py',Path(__file__).resolve()]},proof_sha256=sha(campaign/'q09-ledger.proof.json'))
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
