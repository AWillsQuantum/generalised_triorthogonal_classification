"""Independent full marked-key comparison of rank2 descent with ascending controls."""
import argparse,json,subprocess,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2];sys.path.insert(0,str(D2/'baseline/rank2_gluing'));from catalogues import sha,read,publish
p=argparse.ArgumentParser(description=__doc__);p.add_argument('descent',type=Path);p.add_argument('reference',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.descent=a.descent.resolve();a.reference=a.reference.resolve();a.output=a.output.resolve()
pub=read(a.descent/'publication.json');assert pub['status']=='PASS' and pub['complete_projective_levels'];worker=D2/'baseline/selfdual_descent/build/worker';results=[]
for k,digest in pub['proofs'].items():
 proofpath=a.descent/f'q{int(k):02}-proof.json';assert sha(proofpath)==digest;proof=read(proofpath);assert proof['native_sha256']==sha(worker)
 path=a.reference/f'q{int(k):02}.jsonl';rows=[json.loads(l)for l in path.open()];census=rows.pop();assert census['n']==proof['n'] and census['k']==int(k) and census['r']==2
 assert all(v['check_rows']==proof['check_rows']for v in rows)
 if rows:
  cp=subprocess.run([str(worker),'seed',str(proof['n']),k,*map(str,proof['check_rows'])],input=''.join(' '.join(map(str,v['logical_rows']))+'\n'for v in rows),text=True,capture_output=True,timeout=120,check=True);values=[json.loads(l)for l in cp.stdout.splitlines()];footer=values.pop();assert footer['inputs']==len(rows)
 else:values=[]
 sig=lambda rs:sorted((tuple(v['key']),v['automorphism_order'],v['orbit_size'])for v in rs)
 assert sig(values)==sig(proof['projective_orbits']),(k,len(values),len(proof['projective_orbits']))
 assert len(rows)==proof['nonzero_representatives'] and sum(v['orbit_size']for v in rows)==proof['weighted_nonzero']
 results.append(dict(k=int(k),nonzero_representatives=len(rows),source=str(path.relative_to(D2)),source_sha256=sha(path),descent_proof_sha256=digest))
publish(a.output,dict(schema='d2-rank2-full-projective-descent-control-v1',status='PASS',producer_sha256=sha(Path(__file__)),descent_publication_sha256=sha(a.descent/'publication.json'),native_sha256=sha(worker),levels=results,scope='Exact full physical marked flags, fixed-H groups/masses and nonzero candidate counts agree at every tested level with the independently generated ascending full-isotropic reference.'))
print(len(results),sum(v['nonzero_representatives']for v in results))
