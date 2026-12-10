"""Real flag decoding, exact spill-sort, full pipeline and hostile-input controls."""
import argparse,hashlib,json,os,random,shutil,signal,struct,subprocess,sys,time
from pathlib import Path
from core import packed,sha,sources
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
PIN='6dd9531222dd5d1c2428bbe5bc3d3488a2d462495c49825badc8ca65d822b388'
def run(command,good=True,**kwargs):
 p=subprocess.run(list(map(str,command)),capture_output=True,timeout=180,**kwargs)
 if(p.returncode==0)!=good:raise AssertionError((command,p.returncode,p.stdout[-1000:],p.stderr[-1000:]))
 return p
def dead(pid):
 p=subprocess.run(['ps','-p',str(pid),'-o','state='],capture_output=True,text=True)
 return not p.stdout.strip()or p.stdout.strip().startswith('Z')
def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 worker=HERE/'build/compact';native=BASE/'baseline/projective_descent/build/worker';physical=BASE/'baseline/projective_disk/build/physical'
 decoded_controls=[];seed_controls=[];sample_records=[]
 paths=[BASE/'baseline/projective_descent/validation/n16/q06-ledger.jsonl',BASE/'baseline/projective_descent/validation/n26/q11-ledger.jsonl',
  BASE/'baseline/projective_descent/validation/n28/q12-ledger.jsonl',BASE/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-ledger.jsonl']
 for path in paths:
  proof=json.loads(path.with_suffix('.proof.json').read_bytes());n,k=proof['n'],proof['k'];rows=[json.loads(x)for x in path.read_bytes().splitlines()];s=struct.Struct('>'+str(k+3)+'I')
  binary=a.output/f'n{n}-q{k}.bin';binary.write_bytes(b''.join(s.pack(*row['key'])+row['automorphism_order'].to_bytes(16,'big')for row in rows))
  started=time.monotonic();out=run([worker,'decode',n,k,binary]);elapsed=time.monotonic()-started;decoded=[json.loads(x)for x in out.stdout.splitlines()];assert len(decoded)==len(rows)
  original_ranks=list(map(int,run([physical,n,k],input=''.join(' '.join(map(str,row['logical_rows']))+'\n'for row in rows).encode()).stdout.splitlines()))
  for old,new,rank in zip(rows,decoded,original_ranks,strict=True):
   assert(old['key'],old['automorphism_order'],old['orbit_size'])==(new['flag']['key'],new['flag']['automorphism_order'],new['flag']['orbit_size'])
   assert rank==new['intrinsic_k']
  selected=sorted({i*(len(rows)-1)//7 for i in range(8)})
  payload=''.join(' '.join(map(str,decoded[i]['flag']['logical_rows']))+'\n'for i in selected).encode()
  again=[json.loads(x)for x in run([native,'seed',n,k,(1<<n)-1],input=payload).stdout.splitlines()]
  expected={tuple(rows[i]['key']):rows[i]['automorphism_order']for i in selected}
  assert{tuple(r['key']):r['automorphism_order']for r in again if r['kind']=='projective_orbit'}==expected
  decoded_controls.append(dict(n=n,k=k,flags=len(rows),original_ledger_sha256=sha(path),canonical_binary_sha256=sha(binary),decoded_sha256=hashlib.sha256(out.stdout).hexdigest(),wall_seconds=elapsed))
  seed_controls.append(dict(n=n,k=k,independent_recanonicalized_flags=len(selected)))
  if n==16:sample_records=[binary.read_bytes()[i*s.size+i*16:(i+1)*(s.size+16)]for i in range(len(rows))]
 # Exact external sort with repeated keys, empty files, and forced one-record runs.
 shuffled=sample_records*5;random.Random(123).shuffle(shuffled);f=a.output/'unsorted.bin';f.write_bytes(b''.join(shuffled));empty=a.output/'empty.bin';empty.write_bytes(b'');scratch=a.output/'runs';scratch.mkdir();target=a.output/'sorted.bin'
 r=json.loads(run([worker,'union',9,1,target,scratch,f,empty]).stdout);assert r['unique']==2 and r['occurrences']==10 and r['sort_runs']==10
 assert target.read_bytes()==b''.join(sorted(sample_records))
 faults=[]
 bad=a.output/'bad.bin';bad.write_bytes(sample_records[0][:-1]);run([worker,'decode',16,6,bad],False);faults.append('truncated_record')
 for label,position in [('header',0),('unit',7),('rref',8),('automorphism',len(sample_records[0])-1)]:
  body=bytearray(sample_records[0]);body[position]^=1;bad.write_bytes(body);run([worker,'decode',16,6,bad],False);faults.append(label)
 conflict=bytearray(sample_records[0]);conflict[-1]^=1;bad.write_bytes(sample_records[0]+conflict);out=a.output/'conflict.bin';run([worker,'union',9,1,out,scratch,bad],False);faults.append('conflicting_aut')
 for x in scratch.iterdir():x.unlink()
 # Full compressed fixture, including empty buckets and exact mass accounting.
 frozen=BASE/'baseline/projective_compressed';fixture=frozen/'validation/final-v1';index=fixture/'index.json';campaign=fixture/'campaign';destination=a.output/'pipeline'
 common=[index,campaign,destination,'--index-sha256',sha(index),'--campaign-sha256',sha(campaign/'campaign.json'),'--compressed-package',frozen,
  '--producer',BASE/'baseline/projective_descent','--producer-manifest-sha256',PIN,'--native-worker',native,'--buckets','4','--shards','2','--seconds','30']
 py=[sys.executable,'-B']
 for i in range(2):run([*py,HERE/'partition.py',*common,'--shard',i])
 digest=hashlib.sha256()
 for i in range(2):digest.update((destination/f'partition-{i:03}/manifest.json').read_bytes())
 run([*py,HERE/'reduce.py','collect',*common,'--partition-set-sha256',digest.hexdigest()])
 more=['--partitions-sha256',sha(destination/'partitions.json'),'--compact-worker',worker]
 for i in range(4):run([*py,HERE/'reduce.py','bucket',*common,*more,'--bucket',i,'--records-per-run','1'])
 digest=hashlib.sha256()
 for i in range(4):digest.update((destination/f'bucket-{i:03}-unique.receipt.json').read_bytes())
 assemble=[*py,HERE/'reduce.py','assemble',*common,*more,'--bucket-set-sha256',digest.hexdigest()]
 run(assemble);proof=json.loads((destination/'q06-ledger.proof.json').read_bytes());assert proof['projective_orbits']==2 and proof['projective_mass']==3689185500
 published=[destination/f'q06-{name}'for name in('ledger.jsonl','ledger.proof.json','raw.jsonl','canonical.bin','logical-u32be.bin')];before={str(p):sha(p)for p in published};run(assemble);assert before=={str(p):sha(p)for p in published}
 for i in range(2):run([*py,HERE/'partition.py',*common,'--shard',i])
 spool=destination/'partition-000/bucket-000.bin';body=spool.read_bytes();spool.write_bytes(body+b'X');run([*py,HERE/'reduce.py','bucket',*common,*more,'--bucket','0'],False);spool.write_bytes(body);faults.append('partition_bytes')
 # Timeout/SIGTERM cleanup of a deliberately hostile fixture, outside science.
 harness=a.output/'hostile_harness.py';harness.write_text('import sys,time\nfrom pathlib import Path\nsys.path.insert(0,'+repr(str(HERE))+')\nfrom core import module,call\nf=module("test_common",Path('+repr(str(frozen/'common.py'))+'))\nold=f.load_producer(Path('+repr(str(BASE/'baseline/projective_descent'))+'),'+repr(PIN)+');old.process_control.install_handlers()\ncall(old,[sys.argv[1]],time.monotonic()+float(sys.argv[2]))\n')
 process_faults=[]
 for mode in ('deadline','parent_sigterm'):
  folder=a.output/mode;folder.mkdir();pidfile=folder/'child.pid';fake=folder/'hostile.py'
  fake.write_text('#!'+sys.executable+'\nimport signal,subprocess,sys,time\nfrom pathlib import Path\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\np=subprocess.Popen([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(120)"])\nPath('+repr(str(pidfile))+').write_text(str(p.pid))\ntime.sleep(120)\n');fake.chmod(0o700)
  process=subprocess.Popen([*py,harness,fake,'0.5'if mode=='deadline'else'10'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  limit=time.monotonic()+5
  while not pidfile.exists()and time.monotonic()<limit:time.sleep(.01)
  assert pidfile.exists()
  if mode=='parent_sigterm':process.send_signal(signal.SIGTERM)
  process.communicate(timeout=5);assert process.returncode and dead(int(pidfile.read_text()));process_faults.append(mode)
 result=dict(schema='d2-projective-compact-validation-v1',status='PASS',sources=sources(),validator_source_sha256=sha(Path(__file__).resolve()),native_build_sha256=sha(worker.with_suffix('.build.json')),
  original_native_build_sha256=sha(native.with_suffix('.build.json')),independent_physical_build_sha256=sha(physical.with_suffix('.build.json')),decoding_controls=decoded_controls,
  independent_seed_controls=seed_controls,spill_union=r,full_pipeline_proof_sha256=sha(destination/'q06-ledger.proof.json'),unchanged_resume=before,integrity_faults=faults,process_faults=process_faults)
 (a.output/'audit.json').write_bytes(packed(result));print(json.dumps(result),flush=True)
if __name__=='__main__':main()
