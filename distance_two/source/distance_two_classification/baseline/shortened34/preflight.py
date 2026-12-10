"""Same-byte Linux worker portability and exact sixteen-parent cross-host control."""
import argparse,hashlib,json,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--worker',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();assert sha(a.worker)=='37ee7b3b323ae27309fb0f6f0a9cdf02c5e9071db673cb2764805e97dc6e1d0d';results=[]
 for r in(8,9):
  inp=H/f'pilot-r{r}.txt';expected=[json.loads(x)for x in(H/f'pilot-r{r}.jsonl').read_text().splitlines()];raw=subprocess.check_output([str(a.worker.resolve()),str(inp.resolve()),'0','8'],timeout=60);actual=[json.loads(x)for x in raw.splitlines()];assert actual[:-1]==expected[:-1]
  for field in('kind','n','parent_rank','parent_total','start','count','tested','feasible','children'):assert actual[-1][field]==expected[-1][field]
  results.append(dict(rank=r,input_sha256=sha(inp),reference_sha256=sha(H/f'pilot-r{r}.jsonl'),actual_sha256=hashlib.sha256(raw).hexdigest(),children=len(actual)-1,cpu_seconds=actual[-1]['cpu_seconds']))
 receipt=dict(status='PASS',worker_sha256=sha(a.worker),worker_build_sha256=sha(a.worker.with_suffix('.build.json')),source_sha256=sha(pathlib.Path(__file__).resolve()),controls=results);a.output.parent.mkdir(parents=True,exist_ok=True)
 if a.output.exists():assert json.loads(a.output.read_bytes())['worker_sha256']==receipt['worker_sha256'];return
 a.output.write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__':main()
