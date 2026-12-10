"""Resolve all finite descriptor ties using independently replayed positive maps."""
import json,pathlib,subprocess,time
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
profile=read(H/'fallback13-descriptor-profile.json');assert sha(H/'fallback13-descriptor-profile.json')=='de6a8a264dba2df3e46133db6d6372c18c1f4f0283fa740665327ce269ac093c' and profile['passed']
native=H/'isomorphism2';build=read(H/'isomorphism2.build.json');assert sha(native)==build['binary_sha256'] and sha(H/'isomorphism2.cpp')==build['source_sha256'];out=[]
for descriptor,records in profile['groups'].items():
 reference=next((r for r in records if r['kind']=='physical'),records[0]);members=[]
 for record in records:
  begun=time.monotonic()
  if record==reference:result=dict(found=True,basis_in_source=[1<<j for j in range(13)],nodes=0,timed_out=False)
  else:
   payload=' '.join(map(str,[13,*record['words'],*reference['words']]))+'\n';proc=subprocess.run([str(native.resolve())],input=payload,text=True,capture_output=True,check=True,timeout=35);result=json.loads(proc.stdout)
  assert result['found'] and not result['timed_out'],(descriptor,record,result)
  basis=result['basis_in_source'];assert len(basis)==collect.rank(basis)==13 and all(0<b<8192 for b in basis)
  assert collect.abstract_image(13,record['words'],basis)==reference['words']
  members.append(dict(record=record,basis_to_reference=basis,search_nodes=result['nodes'],elapsed_seconds=time.monotonic()-begun))
  print(json.dumps(dict(descriptor=descriptor[:12],kind=record['kind'],index=record.get('index'),nodes=result['nodes'],seconds=time.monotonic()-begun)),flush=True)
 out.append(dict(descriptor_sha256=descriptor,reference=reference,members=members))
assert len(out)==13 and sum(len(v['members'])for v in out)==48
p=H/'fallback13-equivalence.json';assert not p.exists();p.write_bytes(encode(dict(schema='d2-explicit-finite-intrinsic13-bucket-equivalence-v1',passed=True,scope='All44unit30 intrinsic13 cap2048-fallback flags and4prior fallback primary tensors. Every bucket member has an explicit independently replayed invertible map to its representative. Distinct full numerical invariant descriptors separate the13buckets. Finite-sector completeness additionally requires the pinned complete physical domain and shortening arguments; this witness file makes no universal descriptor-completeness claim.',groups=out,evidence={str(p.relative_to(D)):sha(p)for p in[H/'prove_fallback13.py',H/'fallback13-descriptor-profile.json',H/'isomorphism2',H/'isomorphism2.cpp',H/'isomorphism2.build.json',H/'collect.py']})))
print(json.dumps(dict(passed=True,groups=13,records=48,sha256=sha(p))))
