"""Derive exact q12 normal forms from already audited explicit witness bases.

This is translated evidence, never a fabricated native normalization receipt.
"""
import json,pathlib,sqlite3,struct
import collect
from prepare13 import solve
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
identitypath=D/'results/unit-mid-q12-v1/identity.json';receiptpath=identitypath.parent/'unit12-pareto-task.json';auditpath=D/'verification/unit_mid/q12-pareto-audit.json'
assert sha(identitypath)=='8211aab03faf969462da10c62b683d283670e57884044fe98d56062260416498' and sha(receiptpath)=='c029996bc55d1913f69b04adb8071cc14c980864dabedffaa403a2d1f2674c7e'
identity=read(identitypath);receipt=read(receiptpath);audit=read(auditpath);assert audit['status']=='PASS' and audit['evidence'][str(identitypath.relative_to(D))]==sha(identitypath)
normal_audit_path=D/'verification/unit_mid/output/full-normalization-audit/audit.json';normal_audit=read(normal_audit_path);assert normal_audit['passed']
dbpath=normal_audit_path.parent/'classes.sqlite';assert sha(dbpath)==normal_audit['database_sha256'];db=sqlite3.connect('file:'+str(dbpath.resolve())+'?mode=ro',uri=True)
normal={};parts={}
for tag,evidence in normal_audit['parts_evidence'].items():
 if not tag.startswith('k12-part'):continue
 f=D/'results/perlmutter/unit-mid-4493b9b8d6ae1cb3'/tag/'answers.jsonl';assert sha(f)==evidence['answer_sha256'];parts[str(f.relative_to(D))]=sha(f)
 for line in f.open():
  v=json.loads(line);assert v['index']not in normal;normal[v['index']]=v
rawpath=D/'results/engaging/projective-descent-6dd9531222dd5d1c-n28/q12-raw.jsonl';assert sha(rawpath)==receipt['raw_sha256'];raw=list(map(json.loads,rawpath.open()));raw.pop();assert len(raw)==len(normal)==4366
registry=read(H/'registry12-all-through29.json');entries={};prior_classes={v['output_id']:v for v in identity['classes'].values()}
for record in registry:
 oid=record['output_id'];words=record['words'];entry=dict(record=record)
 if oid in prior_classes:
  cls=prior_classes[oid];i=cls['representative_index'];n=normal[i]['normalization'];assert raw[i]['intrinsic_k']==12 and words==cls['output_words']
  A=receipt['basis_witnesses'][oid];assert len(A)==collect.rank(A)==12 and collect.physical_words([collect.combine(raw[i]['logical_rows'],a)for a in A])==words
  entry.update(source='audited-unit28-physical-witness',physical_index=i,primary_basis_in_physical_rows=A,bounded=n['bounded'],prior_normalization=n)
  if n['bounded']:
   B=[collect.combine(normal[i]['quotient_basis_in_logical_rows'],b)for b in n['basis']];transform=[solve(A,b)for b in B]
   assert len(transform)==collect.rank(transform)==12 and collect.abstract_image(12,words,transform)==n['words']
   entry.update(normalized_words=n['words'],primary_to_normal_basis=transform)
 else:
  q,bounded,key,source_words,basis=db.execute('select q,bounded,key,words,basis from registry where id=?',(oid,)).fetchone();assert q==12 and bounded and json.loads(source_words)==words and key[0]==12
  target=[v[0]for v in struct.iter_unpack('>Q',key[1:])];transform=json.loads(basis);assert len(transform)==collect.rank(transform)==12 and collect.abstract_image(12,words,transform)==target
  entry.update(source='audited-original-abstract-registry',bounded=True,normalized_words=target,primary_to_normal_basis=transform)
 entries[oid]=entry
keys={}
for oid,v in entries.items():
 if v['bounded']:
  key=tuple(v['normalized_words']);assert key not in keys;keys[key]=oid
assert len(entries)==2945 and sum(not v['bounded']for v in entries.values())==24
out=H/'registry12-reuse.json';assert not out.exists();out.write_bytes(encode(dict(schema='d2-explicit-translated-normalization-registry-v1',passed=True,q=12,normalizer_source_sha256='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc',input_registry_sha256=sha(H/'registry12-all-through29.json'),records=entries,evidence={str(p.relative_to(D)):sha(p)for p in[identitypath,receiptpath,auditpath,normal_audit_path,dbpath,rawpath,H/'reuse_registry12.py',H/'prepare13.py',H/'collect.py']},physical_parts=parts,scope='All2945existing through29 intrinsic12 primary tensors are covered. Bounded normal forms and explicit primary-to-normal bases are replayed from previously audited physical or abstract inputs. The24unsupported decisions transport by the proved GL-invariance of the selector; physical primary bases are replayed. This is distinct translated evidence, not a newly executed native canonicalization.')))
print(json.dumps(dict(passed=True,entries=len(entries),bounded=len(keys),fallbacks=24,sha256=sha(out))))
