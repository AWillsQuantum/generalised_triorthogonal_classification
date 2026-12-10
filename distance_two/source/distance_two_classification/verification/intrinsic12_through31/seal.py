"""Check the frozen publication, independent review, and prior-ID namespaces."""
import sqlite3
from audit import D,HERE,sha,read,dump,prior_rows
CERT='85b365dea805527c679beb50adc7a7748d7f3aacd74a1426cb9e9f3976d3f229'
REVIEW='4c68fbc1564eb49563c43d2dc418f2587f3de8f78f6462576ee6c12a3d9b6dca'
def main():
 folder=D/'results/intrinsic12-through31';certpath=folder/'certification.json';assert sha(certpath)==CERT;cert=read(certpath)
 reviewpath=HERE/'independent-math-source-review.json';assert sha(reviewpath)==REVIEW;review=read(reviewpath);assert review['status']=='PASS'
 for field in('sources','evidence'):
  for name,h in review[field].items():assert sha(D/name)==h,name
 for name,h in cert['source_sha256'].items():assert sha(D/name)==h,name
 for name,h in cert['files_sha256'].items():assert sha(folder/name)==h,name
 auditpath=D/cert['independent_audit'];assert sha(auditpath)==cert['independent_audit_sha256'];audit=read(auditpath)
 assert sha(D/cert['independent_checker_build_and_controls'])==cert['independent_checker_build_and_controls_sha256']
 frontier=D/'results/frontier-through29.json';assert sha(frontier)==audit['evidence'][str(frontier.relative_to(D))]
 dbpath=D/'results/unit30-q12-v1/index.sqlite';assert sha(dbpath)==audit['evidence'][str(dbpath.relative_to(D))]
 db=sqlite3.connect('file:'+str(dbpath)+'?mode=ro',uri=True);prior=prior_rows();seen=absent=0
 for oid in prior:
  row=db.execute('SELECT dominated FROM classes WHERE output_id=?',(oid,)).fetchone()
  if row is None:absent+=1
  else:assert row==(1,);seen+=1
 assert(seen,absent)==(2732,213)
 assert db.execute('SELECT count(*) FROM classes WHERE dominated=1').fetchone()==(2732,)
 db.close();out=folder/'publication-admission.json';assert not out.exists()
 dump(out,dict(schema='d2-intrinsic12-through31-publication-admission-v1',status='PASS',certification_sha256=CERT,independent_math_review=str(reviewpath.relative_to(D)),independent_math_review_sha256=REVIEW,independent_audit_sha256=cert['independent_audit_sha256'],all_export_hashes_verified=True,all_source_hashes_verified=True,prior_classes=2945,prior_ids_present_at30=seen,prior_ids_absent_at30=absent,no_new_class_reuses_absent_prior_id=True,source_sha256={str(p.relative_to(D)):sha(p)for p in[HERE/'seal.py',HERE/'audit.py',D/'baseline/indexed_domain/json_stream.py']}))
 print(sha(out),flush=True)
if __name__=='__main__':main()
