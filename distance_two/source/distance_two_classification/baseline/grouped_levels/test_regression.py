"""Compare compact processing with frozen scientific receipts, then replay its evidence."""
import argparse,json,os,subprocess,sys
from pathlib import Path
from common import save,sha
from verify import verify
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]

def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--raw-worker',type=Path,required=True);p.add_argument('--tensor',type=Path,required=True);p.add_argument('--group-worker',type=Path,required=True);p.add_argument('--q8',action='store_true');p.add_argument('--flag-checker',type=Path);a=p.parse_args();a.output=a.output.resolve();a.output.mkdir(parents=True,exist_ok=False)
 domain=D2/('data/tasks25-26.json' if a.q8 else 'baseline/staged-regression-domain.json');reference=D2/('verification/spanning_tensor/q8-regression' if a.q8 else 'baseline/marked_layers/production-validation16');raw=D2/'results/engaging/26-unit-fast-layers-3710647c1f344b6b/raw-cache' if a.q8 else reference/'raw-cache';(a.output/'raw-cache').symlink_to(raw.resolve(),target_is_directory=True)
 cmd=[sys.executable,'-B',str(HERE/'driver.py'),str(domain),str(a.output),'--raw-worker',str(a.raw_worker),'--tensor',str(a.tensor),'--group-worker',str(a.group_worker),'--level-workers','4','--cpus','8','--memory-gib','12','--seconds','600','--level-seconds','300','--operation-seconds','180']
 cmd+=['--task-index','299','--group-workers','2','--tensor-workers','2'] if a.q8 else ['--selection',str(D2/'baseline/staged_production/test-selection.json')]
 with (a.output/'driver.log').open('w') as log:subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT)
 receipts=[]
 for path in sorted(a.output.glob('task-*-orbits.json')):
  actual=json.loads(path.read_text());expected=json.loads((reference/path.name).read_text());assert actual['census']==expected['census']
  if a.q8:
   if not a.flag_checker:raise ValueError('--q8 requires --flag-checker for independent old/new physical orbit matching')
   subprocess.run([sys.executable,'-B',str(D2/'baseline/marked_layers/compare_receipts.py'),str(reference/path.name),str(path),'--flag-checker',str(a.flag_checker),'--output',str(a.output/'orbit-comparison.json')],check=True)
  else:assert actual['candidates']==expected['candidates']
  receipts.append(verify(domain,a.output,actual['inputs']['task']['index'],D2/'verification/spanning_tensor',True,a.tensor))
 result=dict(passed=True,tasks=len(receipts),candidates=sum(x['candidates'] for x in receipts),receipts=receipts,sources={name:sha(HERE/name) for name in ['driver.py','level.py','common.py','verify.py','test_regression.py']});save(a.output/'regression.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ['receipts','sources']}))
if __name__=='__main__':main()
