"""Compare every independent PM shard/ledger to the certified Engaging H."""
import hashlib,json,pathlib
D=pathlib.Path(__file__).resolve().parents[2];H='n30-r2-104619d691af5b07'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
 out=pathlib.Path(__file__).with_name('perlmutter-crossover-complete.json');assert not out.exists()
 P=D/'results/perlmutter/rank2-union30-86eabc3544f2635a-perlmutter'/H;E=D/'results/engaging/rank2-union30-86eabc3544f2635a-engaging'/H;B=D/'baseline/rank2_gluing/projective_native/build-perlmutter';A=D/'verification/rank2_gluing/union30-1046-engaging-audit.json'
 assert sha(A)=='1b4da96f31035a7e8be88d6fec611c192e62baa2e9a80ef99156c23982c9657d'and read(A)['status']=='PASS'
 build=read(B/'worker.build.json');binary=sha(B/'worker');buildhash=sha(B/'worker.build.json');assert build['binary_sha256']==binary
 for name,h in build['inputs']['sources'].items():assert sha(D.parent/name)==h
 eb=read(D/'baseline/rank2_gluing/projective_native/build-engaging/worker.build.json');assert eb['inputs']['sources']==build['inputs']['sources']
 cross=read(B/'crosshost.json');ecross=read(D/'baseline/rank2_gluing/projective_native/build-engaging/crosshost.json');assert cross['status']=='PASS'and cross['native_sha256']==binary and cross['native_build_sha256']==buildhash and cross['cases']==ecross['cases']
 previous=None;levels=[];flags=shards=0
 for k in range(13,3,-1):
  pf=P/f'q{k:02}-proof.json';ef=E/pf.name;p=read(pf);e=read(ef);assert p['status']==e['status']=='PASS'
  i=p['inputs'];assert i['native_sha256']==binary and i['native_build_sha256']==buildhash and i['parent']==previous
  for name,h in i['source_sha256'].items():assert sha(D/name)==h
  for name,h in i['seeds'].items():assert sha(D/name)==h
  assert {x:v for x,v in p.items()if x not in('inputs','shards','elapsed_seconds')}=={x:v for x,v in e.items()if x not in('inputs','shards','elapsed_seconds')}
  assert p['shards'].keys()==e['shards'].keys();count=0
  for name,h in p['shards'].items():
   assert sha(P/name)==h and sha(E/name)==e['shards'][name];s=read(P/name);t=read(E/name);assert s['records']==t['records']and s['footer']==t['footer'];a=s['inputs'];b=t['inputs'];assert a['worker_sha256']==binary and a['worker_build_sha256']==buildhash
   assert a['parent_proof_sha256']==previous['proof_sha256']and a['parent_ledger_sha256']==previous['ledger_sha256']
   ignore={'worker_sha256','worker_build_sha256','parent_proof_sha256'};assert {x:v for x,v in a.items()if x not in ignore}=={x:v for x,v in b.items()if x not in ignore};count+=1
  assert sha(P/f'q{k:02}-flags.jsonl')==sha(E/f'q{k:02}-flags.jsonl')==p['ledger_sha256'];assert sha(P/f'q{k:02}-raw.jsonl')==sha(E/f'q{k:02}-raw.jsonl')==p['raw_sha256']
  previous=dict(count=p['nonalternating_orbits'],ledger=f'q{k:02}-flags.jsonl',ledger_sha256=p['ledger_sha256'],proof=pf.name,proof_sha256=sha(pf));flags+=p['nonalternating_orbits'];shards+=count;levels.append(dict(k=k,flags=p['nonalternating_orbits'],shards=count,perlmutter_proof_sha256=sha(pf),engaging_proof_sha256=sha(ef),raw_sha256=p['raw_sha256'],ledger_sha256=p['ledger_sha256']))
 assert flags==250220
 report=dict(schema='d2-rank2-complete-cross-platform-crossover-v1',status='PASS',job_id=62918726,terminal_state='COMPLETED',exit_code='0:0',elapsed_seconds=433,allocated_nodes=1,allocated_slurm_cpus=256,maximum_batch_rss_kib=4020412,check_space_id=H,independent_physical_flags=flags,independent_native_shards=shards,levels=levels,perlmutter_binary_sha256=binary,perlmutter_build_sha256=buildhash,perlmutter_crosshost_sha256=sha(B/'crosshost.json'),engaging_independent_chain_audit_sha256=sha(A),source_sha256=sha(pathlib.Path(__file__).resolve()),log_sha256=sha(P.parent/'d2-r2-union-62918726.log'),scope='Every PM shard record, complete census footer, parent input, full ledger and raw physical record agrees exactly with the independently audited Engaging campaign. PM-specific binary/build/parent-proof chains and original local source closure are independently verified; all successful evidence is archived on the laptop.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='PASS',sha256=sha(out),flags=flags,shards=shards)),flush=True)
if __name__=='__main__':main()
