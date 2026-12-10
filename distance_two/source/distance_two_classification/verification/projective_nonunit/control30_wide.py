"""Positive real n30 rank5 cross-worker flag and projective-census control."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'baseline/projective_nonunit'));from compare import compare
h='n30-r5-00109daa0d4a6990';folder=D2/'results/laptop/projective30-r5plus'/h
proof=json.loads((folder/'complete.json').read_bytes());rows=proof['inputs']['check_rows'];k=3
plain=D2/'baseline/length30_31/build-local/raw-worker-length31';flag=D2/'verification/selfdual_descent/full-flag-keys'
before=subprocess.check_output([str(plain),'30',str(k),*map(str,rows)],timeout=60,env=dict(os.environ,D2_PREFIX_THREADS='1'))
after=b''.join((folder/f'q{q:02}.jsonl').read_bytes() for q in range(1,k+1))
# The captured prefix was generated with the higher final target K. Projective completeness holds at every q<=K.
result=compare(before,after,flag)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
result.update(schema='d2-n30-wide-native-positive-control-v1',status='PASS',check_space_id=h,physical_levels=k,capture_target=proof['inputs']['target_k'],source_sha256=sha(Path(__file__)),capture_proof_sha256=sha(folder/'complete.json'),raw_worker_sha256=sha(plain),flag_worker_sha256=sha(flag))
out=Path(__file__).with_name('n30-wide-positive-control.json');assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n');print(out)
