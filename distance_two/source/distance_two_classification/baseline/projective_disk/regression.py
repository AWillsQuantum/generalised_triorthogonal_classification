"""Exact materialization/resume regressions against the unchanged producer."""
import argparse,hashlib,json,os,shutil,sqlite3,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 producer=HERE.parent/'projective_descent';manifest=sha(producer/'production-source-manifest.json');reports=[];commands={}
 for n,k,origin in[(16,6,'n16'),(16,4,'n16'),(16,3,'n16'),(26,9,'n26-final')]:
  source=producer/'validation'/origin;dest=a.output/f'n{n}-q{k}';dest.mkdir()
  for item in source.iterdir():
   if any(item.name.startswith(f'q{q:02}-')for q in range(k+1,n//2))or item.name==f'q{k:02}-parts':
    if item.is_dir():shutil.copytree(item,dest/item.name,copy_function=os.link)
    else:shutil.copy2(item,dest/item.name)
  command=[sys.executable,'-B',str(HERE/'continue.py'),'all',str(n),str(k),str(dest),'--producer',str(producer),'--producer-manifest-sha256',manifest,'--parent',str(dest/f'q{k+1:02}-ledger.jsonl'),'--worker',str(producer/'build/worker'),'--validator',str(HERE/'build/physical'),'--workers','2','--seconds','300','--chunk','4'if n==16 else'8']
  start=time.monotonic();subprocess.run(command,check=True,capture_output=True)
  for name in[f'q{k:02}-ledger.jsonl',f'q{k:02}-raw.jsonl']:assert(dest/name).read_bytes()==(source/name).read_bytes(),name
  before=(dest/f'q{k:02}-ledger.proof.json').read_bytes();subprocess.run(command,check=True,capture_output=True);assert before==(dest/f'q{k:02}-ledger.proof.json').read_bytes()
  reports.append(dict(n=n,k=k,seconds=time.monotonic()-start,raw_and_ledger_byte_equality=True,resume_proof_byte_equality=True));commands[(n,k)]=command
 # Coherent body mutation keeps the physical flag valid, its key and weight
 # untouched, and is caught only by replaying the earliest source occurrence.
 original=a.output/'n16-q6';bad=a.output/'tampered-body';shutil.copytree(original,bad)
 db=sqlite3.connect(bad/'q06-dedup.sqlite');key,body=db.execute('SELECT key,body FROM orbits LIMIT 1').fetchone();value=json.loads(body);value['logical_rows'][0],value['logical_rows'][1]=value['logical_rows'][1],value['logical_rows'][0]
 db.execute('DROP TRIGGER reject_conflicting_weight');db.execute('UPDATE orbits SET body=? WHERE key=?',((json.dumps(value)+'\n').encode(),key));db.commit();db.close()
 command=commands[(16,6)].copy();command[6]=str(bad);command[command.index('--parent')+1]=str(bad/'q07-ledger.jsonl')
 result=subprocess.run(command,capture_output=True);assert result.returncode and b'physical representative changed'in result.stderr,result.stderr
 report=dict(passed=True,cases=reports,coherent_checkpoint_body_tamper_rejected=True,sources={x.name:sha(x)for x in[HERE/'continue.py',HERE/'physical.cpp',HERE/'build.py',Path(__file__).resolve()]})
 (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
