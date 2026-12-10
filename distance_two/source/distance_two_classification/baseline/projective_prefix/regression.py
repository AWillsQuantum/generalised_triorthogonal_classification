"""Compare unit-check projective protocols against complete unpruned enumeration."""
import json,os,subprocess,time,resource,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
full=BASE/'marked_layers/production-build-reviewed/raw-worker-layers';pruned=HERE/'raw-worker-projective';key_worker=BASE/'marked_layers/production-build-reviewed/marked-flag-key'
env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs',D2_PREFIX_THREADS='1')

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def run(worker,args,output):
 before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
 with output.open('w') as f:subprocess.run([str(worker),*map(str,args)],stdout=f,stderr=subprocess.PIPE,text=True,check=True,env=env,timeout=180)
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 return {'wall_seconds':time.monotonic()-start,'CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,'worker_sha256':sha(worker),'output_sha256':sha(output)}

def signatures(records):
 rows=[c for c in records if c['kind']=='raw_candidate']
 payload=''.join(' '.join(map(str,[c['n'],c['r'],c['k'],*c['check_rows'],*c['logical_rows']]))+'\n' for c in rows)
 p=subprocess.run([str(key_worker)],input=payload,text=True,capture_output=True,env=env,check=True)
 keys=[json.loads(line) for line in p.stdout.splitlines()]
 assert len(keys)==len(rows)
 answer={}
 for c,k in zip(rows,keys):
  key=tuple(k['key_words']);assert key not in answer
  answer[key]={name:value for name,value in c.items() if name not in {'logical_rows','check_rows'}}
 return answer

results=[]
for n in range(8,25,2):
 q=n//2-1;old=HERE/f'n{n}-full.jsonl';new=HERE/f'n{n}-pruned.jsonl'
 record={'n':n,'maximum_q':q}
 if n<22:record['full_run']=run(full,[n,q,(1<<n)-1],old)
 else:
  old=BASE/f'marked_layers/benchmark-n{n}-layers.jsonl'
  prior=next(x for x in json.loads((BASE/'marked_layers/benchmark.json').read_text()) if x['n']==n)
  record['full_run']={k:v for k,v in prior['runs']['layers'].items() if k!='censuses'}
  record['full_run']['reused_complete_reference']=str(old)
 record['pruned_run']=run(pruned,[n,q,(1<<n)-1],new)
 a=[json.loads(s) for s in old.read_text().splitlines()];b=[json.loads(s) for s in new.read_text().splitlines()]
 ac={c['k']:c for c in a if c['kind']=='census'};bc={c['k']:c for c in b if c['kind']=='projective_census'}
 assert set(ac)==set(bc)==set(range(1,q+1))
 for k in ac:
  assert bc[k]['analytic_full_weighted_isotropic_subspaces']==ac[k]['weighted_subspaces']
  for key in ['weighted_projective','weighted_nonzero','projective_representatives','nonzero_representatives']:assert ac[k][key]==bc[k][key],(n,k,key)
  assert bc[k]['weighted_retained_subspaces']<=ac[k]['weighted_subspaces']
  assert bc[k]['retained_representatives']<=ac[k]['representatives']
  assert bc[k]['full_isotropic_orbit_count'] is None
 assert signatures(a)==signatures(b)
 record.update(status='PASS',candidate_orbits=sum(c['kind']=='raw_candidate' for c in b),full_orbits_by_dimension={k:v['representatives'] for k,v in ac.items()},retained_orbits_by_dimension={k:v['retained_representatives'] for k,v in bc.items()},pruned_attempts=bc[q]['pruned_extension_orbit_attempts_cumulative'],full_file_sha256=sha(old),pruned_file_sha256=sha(new),raw_candidate_bytes_equal=[c for c in a if c['kind']=='raw_candidate']==[c for c in b if c['kind']=='raw_candidate'])
 results.append(record);(HERE/'regression-through24.json').write_text(json.dumps({'status':'PASS','scope':'Unit-check H, every even n8..24; complete projective/nonzero orbit outputs, not full isotropic orbit counts','cases':results,'flag_checker_sha256':sha(key_worker)},indent=2)+'\n')
 print(json.dumps({k:v for k,v in record.items() if k not in {'full_orbits_by_dimension','retained_orbits_by_dimension'}}),flush=True)
