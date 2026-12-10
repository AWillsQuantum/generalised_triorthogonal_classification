"""Explicit tensor-basis grouping of all independently admitted n30 rank2 seeds."""
import gzip,hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline/tensor_bridge'));import bridge
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'));from independent_audit import image,native

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
seed_audit=D2/'verification/rank2_gluing/seed-admission-audit.json';audit=read(seed_audit);assert audit['status']=='PASS';rows=[];bindings=[]
for entry in audit['seed_publications']:
 if entry['n']!=30:continue
 p=D2/entry['publication'];assert sha(p)==entry['publication_sha256'];pub=read(p)
 for h,digest in pub['proofs'].items():
  proofpath=p.parent/h/'proof.json';assert sha(proofpath)==digest;proof=read(proofpath)
  for i,r in enumerate(proof['raw_candidates']):rows.append(r);bindings.append(dict(proof=str(proofpath.relative_to(D2)),proof_sha256=digest,index=i))
matched=[]
for start in range(0,len(rows),32):matched.extend(bridge.match_batch(rows[start:start+32]))
abstract=[]
for raw,(tag,basis)in zip(rows,matched,strict=True):
 bridge.check_basis(raw,tag,basis);q=int(tag.split('_')[0]);words=[int(tag.split('_')[1][i:i+16],16)for i in range(0,len(tag.split('_')[1]),16)];abstract.append((q,words))
answers=native(D2/'verification/intrinsic_normalization/normalize',abstract);groups={};unbounded=[]
for i,((q,words),answer)in enumerate(zip(abstract,answers,strict=True)):
 assert answer['q']==q
 if not answer['bounded']:unbounded.append(i);continue
 assert image(q,words,answer['basis'])==answer['words'];tag=str(q)+'_'+''.join(f'{v:016x}'for v in answer['words'])
 oldbasis=matched[i][1];basis=[]
 for v in answer['basis']:
  value=0
  for j,b in enumerate(oldbasis):
   if v>>j&1:value^=b
  basis.append(value)
 bridge.check_basis(rows[i],tag,basis)
 groups.setdefault(tag,[]).append(dict(candidate=i,physical_basis=basis,normalizer_basis=answer['basis']))
priorpath=D2/'results/verified-named-nonalternating-28-29-31-33.json.gz';prior=json.loads(gzip.decompress(priorpath.read_bytes()));assert prior['status']=='PASS'
report=dict(schema='d2-rank2-seed-normalized-bases-v1',status='PASS',seed_admission_sha256=sha(seed_audit),producer_sha256=sha(Path(__file__)),native_sha256=sha(D2/'verification/intrinsic_normalization/normalize'),native_source_sha256=sha(D2/'verification/intrinsic_normalization/normalize.cpp'),group_worker_sha256=sha(bridge.WORKER),group_build_sha256=sha(bridge.WORKER.with_suffix('.build.json')),replay_sha256=sha(D2/'verification/intrinsic_normalization/independent_audit.py'),prior_dictionary_sha256=sha(priorpath),raw=rows,bindings=bindings,groups=groups,unbounded_candidate_indices=unbounded,known_original_ids={tag:prior['bounded'][tag]for tag in groups if tag in prior['bounded']},scope='Explicit verified basis grouping only; unseen tags have no newly assigned primary output identity, and unbounded cases remain unresolved.')
out=D2/'results/rank2-seed-normalized-bases.json';assert not out.exists();out.write_text(json.dumps(report,separators=(',',':'))+'\n');print('physical',len(rows),'boundedclasses',len(groups),'known',len(report['known_original_ids']),'fallback',unbounded,'newq12',sum(tag.startswith('12_')for tag in groups))
