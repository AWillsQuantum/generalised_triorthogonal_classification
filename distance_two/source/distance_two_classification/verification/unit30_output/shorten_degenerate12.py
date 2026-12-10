"""Construct and replay every omitted degenerate unit30/k12 shortening witness."""
import collections,hashlib,json,pathlib,sys
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification/alternating_reduction'));import audit_even as prior
import collect
sha=collect.sha;read=collect.read;encode=collect.encode
manifest=read(H/'input12-stream/full/manifest.json');assert sha(H/'input12-stream/full/manifest.json')=='93703cafd8a372187e78f07c48f3b2a4513a2011cf38fb807180a971060f2d1f'
indexfile=H/'input12-stream/full/degenerate-indices.jsonl';assert sha(indexfile)==manifest['degenerate_indices_sha256'];wanted={v['index']:v for v in map(json.loads,indexfile.open())};assert len(wanted)==2253
rawpath=D/'results/perlmutter/projective-unit30-ranges-4baaa3efff5019db/q12-raw.jsonl';witnesses={};counts=collections.Counter();digest=hashlib.sha256()
with rawpath.open('rb')as stream:
 for i,line in enumerate(stream):
  digest.update(line)
  if i not in wanted:continue
  r=json.loads(line);assert hashlib.sha256(encode(r)).hexdigest()==wanted[i]['raw_record_sha256'];q=r['intrinsic_k'];assert q==wanted[i]['intrinsic_k']<12
  v=prior.force(30,r['check_rows'],r['logical_rows'],q);assert v['n']<=28 and v['N']==v['w']==q+1<13
  assert prior.tensor(v['logical_rows'])==prior.tensor([r['logical_rows'][j]for j in v['selected_indices']]);literal=prior.literal_witness(v);assert literal['schedule']['width']==q+1;witnesses[str(i)]=literal;counts[(q,v['n'])]+=1
assert digest.hexdigest()==manifest['raw_sha256']=='a9c08044c1584d7fa40cca9ffdf3b567b54223e9bbd315cb109fdee0edcc5878' and set(map(int,witnesses))==set(wanted)
certpath=D/'results/through29-certification.json';cert=read(certpath);assert cert['status']=='PASS' and cert['maximum_input_length']==29 and cert['complete_within_scope']
out=H/'degenerate12-shortening.json';assert not out.exists();report=dict(schema='d2-unit30-k12-degenerate-strict-shortening-v1',passed=True,raw_sha256=manifest['raw_sha256'],witnesses=witnesses,counts=[dict(intrinsic=q,n=n,count=c)for(q,n),c in sorted(counts.items())],source_sha256=sha(__file__),dependency_sha256={str(p.relative_to(D)):sha(p)for p in [D/'verification/alternating_reduction/audit.py',D/'verification/alternating_reduction/audit_even.py',D/'verification/alternating_reduction/PROOF.md',D/'verification/alternating_reduction/STRICT_EVEN.md',H/'collect.py',D/'verification/audit_through25.py',certpath,indexfile,H/'input12-stream/full/manifest.json']},width_source_sha256=sha(D.parent/'research/verification/width.py'),scope='All2253degenerate physicalk12 flags have explicit exact-distance-two projective unit witnesses at even n<=28 and N=w=q+1<13. The complete through29 frontier therefore dominates them within the fixed exact-distance-two classification, without assigning them speculative canonical IDs.')
out.write_bytes(encode(report));print(json.dumps(dict(passed=True,witnesses=len(witnesses),counts=report['counts'],sha256=sha(out))))
