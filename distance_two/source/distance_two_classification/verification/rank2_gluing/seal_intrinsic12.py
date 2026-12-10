"""Close the actual matrix-replayer import chain without mutating v1 evidence."""
import hashlib,inspect,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
folder=D2/'results/rank2-intrinsic12-v1';oldpath=folder/'certification.json';old=read(oldpath)
assert sha(oldpath)=='ea5264690a112c3448ba6b08c6f5d1706a3f574de1348c570fe4ba760d0a7931'
helper=Path(inspect.getsourcefile(verify_matrix.__globals__['rank'])).resolve();assert helper==D2/'verification/audit_through25.py'
assert sha(folder/'frontier.json')==old['frontier_sha256']
for row in read(folder/'frontier.json')['protocols']:verify_matrix(row)
audit=D2/'verification/rank2_gluing/intrinsic12-independent-math-audit.json';math=read(audit);assert math['status']=='PASS'
supplement=dict(schema='d2-intrinsic12-source-closure-supplement-v1',status='PASS',original_certificate_sha256=sha(oldpath),frontier_sha256=old['frontier_sha256'],actual_import='audit_cutoff.verify_matrix -> audit_through25.rank',additional_source_sha256={str(helper.relative_to(D2)):sha(helper)},verifier_sha256=sha(Path(__file__).resolve()),independent_math_audit_sha256=sha(audit),replayed_matrices=99,scope='Provenance closure only. The imported rank function uses Python built-ins and has no further nonstandard dependency. Scientific rows, identities, coverage and all original evidence remain unchanged.')
path=folder/'source-closure-supplement.json';assert not path.exists();path.write_bytes(encode(supplement))
closed=dict(old);closed['schema']='d2-nonalternating-intrinsic12-sector-certification-v2';closed['source_sha256']={**old['source_sha256'],str(helper.relative_to(D2)):sha(helper),str(Path(__file__).resolve().relative_to(D2)):sha(Path(__file__).resolve())};closed['evidence']={**old['evidence'],str(oldpath.relative_to(D2)):sha(oldpath),str(path.relative_to(D2)):sha(path),str(audit.relative_to(D2)):sha(audit)}
out=folder/'certification-source-closed.json';assert not out.exists();out.write_bytes(encode(closed));print(sha(out))
