"""Finite local supplementary watcher; never submits jobs or alters official data."""
import fcntl,hashlib,json,subprocess,sys,time
from pathlib import Path
H=Path(__file__).resolve().parent;D=H.parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
lock=(H/'pm-final-comparison-watch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
verifier=H/'compare_pm_final.py';pin='b367a6961724867cb99b402a0e27c85caac2964d55e042c99e47e811d823d373'
publication=D/'results/unit30-q11-complete-normalization/fallback/resolution.json'
deadline=time.monotonic()+7200
while not publication.exists():
 if time.monotonic()>=deadline:raise TimeoutError('Supplementary publication wait ended; no classification assertion')
 time.sleep(20)
assert sha(verifier)==pin
inputs=H/'pm-final-comparison-inputs';inputs.mkdir(exist_ok=True)
handoff=(D/'cluster/q11-graph-farm-ready.json').read_bytes();handoff_pin=hashlib.sha256(handoff).hexdigest()
copy=inputs/('handoff-'+handoff_pin+'.json')
if copy.exists():assert copy.read_bytes()==handoff
else:copy.write_bytes(handoff)
output=H/'pm-final-official-comparison-v1'
command=[sys.executable,'-B',str(verifier),'--resolution',str(publication),'--resolution-sha256',sha(publication),
 '--physical',str(D/'data/unit30-q11-complete/q11-logical-u32be.bin'),'--farm-handoff',str(copy),
 '--farm-handoff-sha256',handoff_pin,'--output',str(output)]
subprocess.run(command,check=True,timeout=120)
audit=output/'audit.json';result=json.loads(audit.read_bytes());assert result['status']=='PASS'
receipt=dict(status='PASS',schema='d2-supplementary-pm-comparison-handoff-v1',audit=str(audit.relative_to(D)),audit_sha256=sha(audit),
 source_release_sha256=sha(H/'pm-final-verifier-source-manifest.json'),independent_source_review_sha256=sha(H/'pm-final-data-source-review.json'),
 watcher_sha256=sha(Path(__file__)),command=command,official_database_unchanged=True,final_gate_dependency=False)
(output/'handoff.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt),flush=True)
