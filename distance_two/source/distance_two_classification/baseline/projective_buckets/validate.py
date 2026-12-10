from pathlib import Path
import hashlib,json,subprocess,sys,tarfile,tempfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];D2=ROOT/'distance_two_classification';PROD=D2/'baseline/projective_descent';RANGES=D2/'baseline/projective_ranges';DISK=D2/'baseline/projective_disk'
def sha(path):
 with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(args):
 r=subprocess.run(args,capture_output=True,text=True)
 if r.returncode:raise RuntimeError(r.stdout+r.stderr)
 return r
out=HERE/('validation-'+sha(HERE/'pipeline.py')[:12]);out.mkdir(exist_ok=True);manifestsha='9ff980ec315f544bbc894edf534d359486fd4d3809f16d7e57caa8c8ff098c20';results=[]
with tempfile.TemporaryDirectory(prefix='d2-range-package-')as temp:
 package=Path(temp)
 with tarfile.open(D2/'staging/projective-ranges-9ff980ec315f544b.tar.gz')as archive:archive.extractall(package,filter='data')
 for name,n,k in [('n16',16,6),('n16-zero',16,4),('n16-empty',16,2),('n26',26,9)]:
  reference=PROD/'validation'/('n16'if n==16 else'n26-final');campaign=out/name;campaign.mkdir(exist_ok=True)
  partsrc=reference/f'q{k:02}-parts';proof=json.loads((reference/f'q{k:02}-ledger.proof.json').read_bytes())
  if proof['parts']:
   partcount=json.loads((reference/proof['parts'][0]['receipt']).read_bytes())['inputs']['count'];(campaign/f'q{k:02}-parts').symlink_to(partsrc.resolve(),target_is_directory=True)
  else:partcount=64
  index=campaign/'index.json';parent=reference/f'q{k+1:02}-ledger.jsonl'
  run([sys.executable,str(RANGES/'index.py'),str(parent),str(index),'--producer',str(PROD),'--producer-manifest-sha256',sha(PROD/'production-source-manifest.json'),'--validator',str(DISK/'build/physical'),'--validator-source',str(DISK),'--chunk',str(partcount)])
  common=[str(campaign),'--index',str(index),'--index-sha256',sha(index),'--range-package',str(package/'distance_two_classification/baseline/projective_ranges'),'--range-manifest-sha256',manifestsha,'--producer',str(PROD),'--producer-manifest-sha256',sha(PROD/'production-source-manifest.json'),'--worker',str(PROD/'build/worker'),'--buckets','4','--validator',str(DISK/'build/physical'),'--validator-source',str(DISK),'--seconds','600']
  run([sys.executable,str(HERE/'pipeline.py'),'partition',*common])
  common+=['--expected-partition-sha256',sha(campaign/f'q{k:02}-bucket-union/partition/manifest.json')]
  for i in range(4):run([sys.executable,str(HERE/'pipeline.py'),'bucket',*common,'--bucket',str(i)])
  rh=hashlib.sha256()
  for i in range(4):rh.update((campaign/f'q{k:02}-bucket-union/bucket-{i:03}-unique.receipt.json').read_bytes())
  common+=['--expected-bucket-receipts-sha256',rh.hexdigest()]
  run([sys.executable,str(HERE/'pipeline.py'),'assemble',*common])
  checks={suffix:sha(campaign/f'q{k:02}-{suffix}')==sha(reference/f'q{k:02}-{suffix}')for suffix in('ledger.jsonl','raw.jsonl')};assert all(checks.values()),name
  # Same output must survive idempotent assembly and existing bucket reuse.
  before=sha(campaign/f'q{k:02}-ledger.proof.json');run([sys.executable,str(HERE/'pipeline.py'),'assemble',*common]);assert sha(campaign/f'q{k:02}-ledger.proof.json')==before
  run([sys.executable,str(HERE/'pipeline.py'),'bucket',*common,'--bucket','0'])
  results.append(dict(name=name,n=n,k=k,projective_orbits=proof['projective_orbits'],exact_ledger_and_raw_bytes=True,immutable_resume=True))
report=dict(passed=True,pipeline_sha256=sha(HERE/'pipeline.py'),cases=results);(out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
