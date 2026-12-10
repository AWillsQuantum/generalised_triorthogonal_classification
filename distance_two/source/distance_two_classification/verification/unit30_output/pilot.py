"""Bounded stratified pilot of the unchanged exact intrinsic normalizer."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time,resource
H=Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification/unit_mid/output'));import stream_batch as old
rawpath=D/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-raw.jsonl';assert old.sha(rawpath)=='4374127815240b6cd7944d821ee382418048fa3e71cf0830854bcf386fa7a838'
rows=[json.loads(x)for x in rawpath.open()];rows.pop();indices=sorted({i*(len(rows)-1)//63 for i in range(64)})
records=[]
for i in indices:
 row=rows[i];physical,basis=old.quotient(row['logical_rows']);words=old.words(physical);assert len(physical)==row['intrinsic_k'];records.append(dict(index=i,raw=row,q=len(physical),words=words,quotient_basis=basis))
output=H/'pilot64';assert not output.exists();output.mkdir();(output/'inputs.json').write_bytes(old.encode(records))
worker=D/'verification/intrinsic_normalization/normalize';env=dict(os.environ);env['DYLD_LIBRARY_PATH']='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs'
begun=time.monotonic();run=subprocess.run([str(worker)],input=''.join(' '.join(map(str,[r['q'],*r['words']]))+'\n'for r in records),text=True,capture_output=True,check=True,timeout=120,env=env)
results=[json.loads(x)for x in run.stdout.splitlines()];assert len(results)==len(records)
for row,value in zip(records,results,strict=True):
 assert row['q']==value['q']
 if value['bounded']:assert old.algebra.image(row['q'],row['words'],value['basis'])==value['words']
(output/'answers.json').write_bytes(old.encode(results));(output/'resources.txt').write_text(run.stderr+'\n'+str(resource.getrusage(resource.RUSAGE_CHILDREN)))
report=dict(passed=True,records=len(records),bounded=sum(x['bounded']for x in results),seconds=time.monotonic()-begun,source_sha256=old.sha(__file__),normalizer_sha256=old.sha(worker),normalizer_build_sha256=old.sha(worker.with_suffix('.build.json'))if worker.with_suffix('.build.json').exists()else old.sha(worker.parent/'build.json'),raw_sha256=old.sha(rawpath),inputs_sha256=old.sha(output/'inputs.json'),answers_sha256=old.sha(output/'answers.json'))
(output/'audit.json').write_bytes(old.encode(report));print(json.dumps(report))
