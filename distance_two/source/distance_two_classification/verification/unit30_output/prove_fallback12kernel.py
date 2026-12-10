"""Positive equivalence witnesses for finite q12 descriptor buckets; no negative search claim."""
import argparse,concurrent.futures,hashlib,json,pathlib,subprocess,time
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode

def main():
 p=argparse.ArgumentParser();p.add_argument('profile',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--profile-sha256',required=True);p.add_argument('--cache',type=pathlib.Path,required=True);p.add_argument('--workers',type=int,default=4);a=p.parse_args();assert __debug__ and not a.output.exists() and 1<=a.workers<=8 and sha(a.profile)==a.profile_sha256
 profile=read(a.profile);assert profile['passed'];native=H/'isomorphism12kernel';build=read(native.with_suffix('.build.json'));assert sha(native)==build['binary_sha256'] and sha(H/'isomorphism12kernel.cpp')==build['source_sha256'] and sha(D/'verification/intrinsic_normalization/normalize.cpp')==build['included_normalizer_sha256'];assert sha(H/'kernel_colors.hpp')==build['header_sha256'];a.cache.mkdir(parents=True,exist_ok=True)
 identity=dict(native_sha256=sha(native),build_sha256=sha(native.with_suffix('.build.json')),search_source_sha256=sha(H/'isomorphism12kernel.cpp'),normalizer_source_sha256=build['included_normalizer_sha256']);groups=[]
 def solve(args):
  record,reference=args;begun=time.monotonic();inputs=dict(q=12,source=record['words'],target=reference['words'],identity=identity);digest=hashlib.sha256(encode(inputs)).hexdigest();path=a.cache/(digest+'.json')
  if path.exists():cached=read(path);assert cached['inputs']==inputs;result=cached['result']
  elif record['words']==reference['words']:result=dict(q=12,found=True,basis_in_source=[1<<j for j in range(12)],nodes=0,timed_out=False)
  else:
   proc=subprocess.run([str(native.resolve())],input=' '.join(map(str,[12,*record['words'],*reference['words']]))+'\n',text=True,capture_output=True,timeout=35)
   if proc.returncode:result=dict(q=12,found=False,timed_out=False,error=proc.stderr[-4096:])
   else:result=json.loads(proc.stdout)
  if result['found']:
   basis=result['basis_in_source'];assert len(basis)==collect.rank(basis)==12 and all(0<x<4096 for x in basis)
   replay=collect.physical_words([collect.combine(record['physical_rows'],x)for x in basis])if record['kind']=='physical'else collect.abstract_image(12,record['words'],basis)
   assert replay==reference['words']
   if not path.exists():path.write_bytes(encode(dict(inputs=inputs,result=result)))
  return dict(record=record,found=result['found'],basis_to_reference=result.get('basis_in_source'),search_nodes=result.get('nodes'),timed_out=result.get('timed_out'),error=result.get('error'),elapsed_seconds=time.monotonic()-begun,cache_sha256=sha(path)if path.exists()else None)
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  for descriptor,records in profile['groups'].items():
   reference=next((x for x in records if x['kind']=='prior'),records[0]);members=list(pool.map(solve,[(r,reference)for r in records]));groups.append(dict(descriptor_sha256=descriptor,reference=reference,members=members));print(json.dumps(dict(descriptor=descriptor[:12],members=len(members),unresolved=sum(not x['found']for x in members))),flush=True)
 unresolved=sum(not r['found']for g in groups for r in g['members']);out=dict(schema='d2-explicit-finite-intrinsic12-bucket-equivalence-v1',passed=not unresolved,complete_profile=profile['complete_physical_part_coverage'],unresolved=unresolved,groups=groups,evidence={str(p.resolve().relative_to(D)):sha(p)for p in[a.profile,H/'prove_fallback12kernel.py',native,native.with_suffix('.build.json'),H/'isomorphism12kernel.cpp',H/'collect.py',H/'kernel_colors.hpp']},scope='Every successful positive basis is independently replayed. Search timeouts are unresolved, never inequivalence. Full descriptor inequalities separate buckets. Final finite-sector completeness additionally requires the independently audited complete physical domain and shortening arguments.')
 a.output.write_bytes(encode(out));print(json.dumps(dict(passed=not unresolved,groups=len(groups),records=sum(len(g['members'])for g in groups),unresolved=unresolved,sha256=sha(a.output))))
if __name__=='__main__':main()
