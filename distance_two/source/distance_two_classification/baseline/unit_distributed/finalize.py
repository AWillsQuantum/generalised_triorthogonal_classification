"""Verify complete range union, materialize exact raw candidates and index the next level."""
import argparse,json,sys
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('program',type=Path);p.add_argument('campaign',type=Path);p.add_argument('--n',type=int,required=True);p.add_argument('--parent-q',type=int,required=True);p.add_argument('--worker',type=Path,required=True);p.add_argument('--next-segment-size',type=int,default=1024);p.add_argument('--seconds',type=int,default=1200);a=p.parse_args();sys.path.insert(0,str(a.program.resolve()));import driver,indexed
 n,q=a.n,a.parent_q;parent=a.campaign/'ledgers'/f'n{n}-q{q}.jsonl';index_path=a.campaign/'indexes'/f'n{n}-q{q}'/'index.json';index=indexed.read_index(index_path);shards=[]
 for i,segment in enumerate(index['segments']):
  path=a.campaign/'shards'/f'n{n}-q{q+1}'/f'shard-{i:06}.jsonl';info=json.loads(path.with_suffix('.receipt.json').read_text())
  if info['index_sha256']!=driver.digest(index_path) or info['segment_id']!=i or info['segment_sha256']!=segment['sha256'] or info['worker_sha256']!=driver.digest(a.worker):raise ValueError('Mixed range provenance')
  shards.append(path)
 out=a.campaign/'ledgers'/f'n{n}-q{q+1}.jsonl'
 if out.with_suffix('.receipt.json').exists():
  it,header,info,rh=driver.checked_parent(out);weighted=sum(row['orbit_size'] for row in it)
  if len(info['shards'])!=len(shards) or any(driver.digest(path.with_suffix('.receipt.json'))!=saved['receipt_sha256'] for path,saved in zip(shards,info['shards'],strict=True)):raise ValueError('Existing union came from other shard set')
 else:info=driver.merge(parent,shards,out);weighted=info['weighted_subspaces'];header=info['header']
 expected=indexed.count_isotropic(n,q+1)
 if weighted!=expected:raise ValueError('Exact symplectic child count differs')
 raw=a.campaign/'materialized'/f'n{n}-q{q+1}.jsonl';raw.parent.mkdir(exist_ok=True)
 if not raw.with_suffix('.receipt.json').exists():driver.materialize(a.worker,out,raw,a.seconds)
 raw_info=json.loads(raw.with_suffix('.receipt.json').read_text())
 if raw_info['stdout_sha256']!=driver.digest(raw) or raw_info['parent_sha256']!=driver.digest(out) or raw_info['parent_receipt_sha256']!=driver.digest(out.with_suffix('.receipt.json')) or raw_info['worker_sha256']!=driver.digest(a.worker):raise ValueError('Materialization identity differs')
 count=weight=0;census=None
 with raw.open() as f:
  for line in f:
   value=json.loads(line)
   if value['kind']=='census':
    if census is not None:raise ValueError('Duplicate census')
    census=value
   elif value['kind']=='raw_candidate' and census is None:count+=1;weight+=value['orbit_size']
   else:raise ValueError('Malformed raw stream')
 if census is None or census['weighted_subspaces']!=expected or census['representatives']!=header['orbit_count'] or count!=census['nonzero_representatives'] or weight!=census['weighted_nonzero']:raise ValueError('Raw census differs')
 next_index=a.campaign/'indexes'/f'n{n}-q{q+1}'
 if not (next_index/'index.json').exists():indexed.make_index(out,next_index,a.next_segment_size)
 else:
  saved=indexed.read_index(next_index/'index.json')
  if saved['parent_sha256']!=driver.digest(out):raise ValueError('Existing next index differs')
 report=dict(schema='d2-distributed-full-level-finalization-v1',passed=True,n=n,q=q+1,parent_index_sha256=driver.digest(index_path),full_ledger_sha256=driver.digest(out),full_ledger_receipt_sha256=driver.digest(out.with_suffix('.receipt.json')),raw_sha256=driver.digest(raw),raw_receipt_sha256=driver.digest(raw.with_suffix('.receipt.json')),next_index_sha256=driver.digest(next_index/'index.json'),census=census,finalizer_sha256=driver.digest(__file__))
 driver.atomic_json(a.campaign/f'finalization-n{n}-q{q+1}.json',report);print(json.dumps(report))
if __name__=='__main__':main()
