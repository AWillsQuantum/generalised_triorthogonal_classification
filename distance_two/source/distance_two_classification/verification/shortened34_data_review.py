"""Independent complete padded-parent replay for the rank8/9 length34 lanes."""
import hashlib,json,pathlib
D=pathlib.Path(__file__).resolve().parents[1]
H=D/'baseline/shortened34'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def main():
 source=H/'input';manifest=source/'manifest.json';m=json.loads(manifest.read_bytes());previous=D/'analysis/check-domain-n33-audit.json';old=json.loads(previous.read_bytes())
 assert m['n']==34 and m['ranks']==[8,9]and m['complete_parent_domain']and old['passed']and old['length']==33 and sha(previous)==m['previous_audit_sha256']
 assert m['native_worker_sha256']==old['native_sha256']and m['native_build_sha256']==old['build_receipt_sha256']and m['native_source_hashes']==old['source_hashes']
 totals={};seen=[]
 for rank in(8,9):
  info=m['parent_sources'][str(rank)];path=D/'results/engaging/check-domain-n33'/info['source'];assert sha(path)==info['source_sha256']==old['receipt_sha256_inventory'][info['source']]
  with path.open('rb')as original:
   header=original.readline().split();assert header==[b'D2CHECK1',b'33',b'8',b'1',str(rank-1).encode(),str(info['records']).encode()];cursor=0
   for part in m['parts']:
    if part['r']!=rank:continue
    assert part['first']==cursor and 0<part['count']<=m['chunk'];file=source/part['file'];assert sha(file)==part['sha256']
    with file.open('rb')as f:
     assert f.readline().split()==[b'D2CHECK1',b'34',b'8',b'1',str(rank-1).encode(),str(part['count']).encode()];body=hashlib.sha256()
     for _ in range(part['count']):
      row=f.readline();assert row and row==original.readline();body.update(row);values=list(map(int,row.split()));assert len(values)==rank-1 and all(0<x<1<<33 for x in values)
     assert not f.read(1)and body.hexdigest()==part['body_sha256']
    cursor+=part['count'];seen.append(part['id'])
   assert cursor==info['records']and not original.read(1);totals[rank]=cursor
 assert seen==list(range(len(m['parts'])))and totals=={8:856476,9:272979}
 out=D/'verification/shortened34-data-source-review.json';assert not out.exists()
 report=dict(schema='d2-shortened34-independent-data-source-review-v1',status='PASS',parent_manifest_sha256=sha(manifest),prior_complete_audit_sha256=sha(previous),parent_counts=totals,parts=len(seen),sources={str(p.relative_to(D)):sha(p)for p in[H/'prepare.py',H/'run.py',H/'process_control.py',H/'resource_exec.py',pathlib.Path(__file__).resolve()]},checks=['Every padded packet is an exact consecutive byte slice of the complete audited n33 rank7/8 parent files; only the ambient header changes33 to34.','The native worker and build remain exactly those bound by the complete n33 audit.','Runtime validates ordered child rows and the exact local parent range footer, streams lossless compressed bytes and hashes, and publishes only successful complete native ranges.','Bounded pending work, finite native and overall timers, process-group cleanup, and source/binary/packet identities are preserved.','A compressed target without a receipt is preserved as uncommitted before recomputation, avoiding nondeterministic CPU-time footer conflicts on recovery.','A completed lane claims only its assigned parent ranges; global child-key union and independent rank census remain separate required steps.'],scope='Full parent-packet replay and read-only source review. No new native child enumeration or independent process fault test is claimed here.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(sha(out),flush=True)
if __name__=='__main__':main()
