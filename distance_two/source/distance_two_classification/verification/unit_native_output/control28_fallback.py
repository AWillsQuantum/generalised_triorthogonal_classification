"""Replay 28 authentic early unsupported flags through the unchanged pipeline."""
import hashlib,json,os,pathlib,struct,subprocess,sys
import codec
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,v):p.write_text(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n')
def main():
 out=H/'early28-fallback-control';out.mkdir(exist_ok=False)
 original=D2/'data/unit30-q11-positive-cohort/q11-logical-u32be.bin'
 evidence=D2/'results/unit30-q11-cohort-a985d61b18e4e02b/P1/unsupported-checkpoints-first.json'
 assert sha(evidence)=='94d7430868e5eced184b39486498e45c3446359a4b560c11d092b1d481d29c26'
 source=json.loads(evidence.read_bytes());assert sha(original)==source['physical_input_sha256'];selected=sorted(source['records'],key=lambda r:r['physical_index']);assert len(selected)==28
 raw=out/'logical-u32be.bin';indices=[]
 with original.open('rb')as f,raw.open('xb')as w:
  for row in selected:
   f.seek(44*row['physical_index']);body=f.read(44);logical=list(struct.unpack('>11I',body));assert logical==row['logical_rows']and codec.words(logical)==row['words'];codec.replay(30,11,logical,row['selection']);w.write(body);indices.append(row['physical_index'])
 proof=out/'pilot.json';put(proof,dict(schema='d2-projective-canonical-pilot-v1',n=30,k=11,files={raw.name:sha(raw)},records=28,complete=False,original_input_sha256=source['physical_input_sha256'],original_producer_proof_sha256=source['physical_proof_sha256'],original_physical_ordinals=indices,original_checkpoint_evidence_sha256=sha(evidence),scope='Positive compact control only; 28 rows are byte-exact extractions from the independently certified but incomplete original cohort.'))
 env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
 def call(script,*args,seconds=120):
  r=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],check=True,capture_output=True,text=True,env=env,timeout=seconds);print(r.stdout.strip(),flush=True)
 plan=out/'plan.json';call(H/'plan.py','--input',raw,'--proof',proof,'--proof-sha256',sha(proof),'--pilot','--chunk','7','--output',plan)
 campaign=out/'normalization';worker=H/'build-v2/worker';audit=H/'build-v2/audit'
 call(H/'run.py','--plan',plan,'--plan-sha256',sha(plan),'--input',raw,'--output',campaign,'--worker',worker,'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',audit,'--audit-build-sha256',sha(audit.with_suffix('.build.json')),'--workers','2','--seconds','60','--native-seconds','30','--local-no-address-cap')
 rp=campaign/'shard-0000-of-0001.json';reports=out/'reports.json';put(reports,[dict(file=rp.name,sha256=sha(rp))]);collector=H/'collect-build/collect';groups=out/'groups'
 call(H/'collect.py','--plan',plan,'--plan-sha256',sha(plan),'--campaign',campaign,'--identity-sha256',sha(campaign/'identity.json'),'--reports',reports,'--reports-sha256',sha(reports),'--worker',collector,'--build-sha256',sha(collector.with_suffix('.build.json')),'--output',groups,'--seconds','60')
 gp=groups/'groups.json';g=json.loads(gp.read_bytes());assert g['unsupported']==28 and g['bounded_classes']==0 and not g['complete_physical_domain']
 fallback=D2/'verification/frontier30/fallback11';resolutions=out/'resolved';call(fallback/'resolve.py','--groups',gp,'--expected-sha256',sha(gp),'--search-ms','1500','--legacy-seconds','60',raw,resolutions,seconds=240)
 publication=out/'fallback';call(fallback/'publish.py','--groups',gp,'--expected-sha256',sha(gp),'--legacy-seconds','60',raw,resolutions,publication,seconds=240)
 result=json.loads((publication/'resolution.json').read_bytes());assert result['status']=='PASS'and result['unsupported_physical']==28
 audit=dict(schema='d2-unit11-early-checkpoint-fallback-control-v1',status='PASS',complete_physical_domain=False,records=28,original_indices=indices,source_input_sha256=source['physical_input_sha256'],original_checkpoint_evidence_sha256=sha(evidence),fixture_sha256=sha(raw),fixture_proof_sha256=sha(proof),groups_sha256=sha(gp),fallback_resolution_sha256=sha(publication/'resolution.json'),classes=result['records']['classes'],prior_class_matches=result['prior_class_matches'],new_classes=result['new_classes'],sources={str(p.relative_to(D2)):sha(p)for p in(H/'control28_fallback.py',H/'codec.py',H/'plan.py',H/'run.py',H/'collect.py',fallback/'resolve.py',fallback/'publish.py')},scope='Positive extracted-control equivalence only. Per-record explicit maps and literal physical schedules are verified by the unchanged fallback publisher. No global output/unsupported completeness is inferred.')
 put(out/'audit.json',audit);print(json.dumps(audit),flush=True)
if __name__=='__main__':main()
