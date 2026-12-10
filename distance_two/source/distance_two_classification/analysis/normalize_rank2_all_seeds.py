"""Explicit normalized bases for the complete 755 maximal rank-two flags."""
import gzip,hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline/tensor_bridge'));import bridge
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'));from independent_audit import image,native
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
domain_path=D2/'data/rank2-maximal-seeds30.json';assert sha(domain_path)=='32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a';domain=read(domain_path)
rows=[];bindings=[]
for group in domain['groups']:
 for stratum in group['strata']:
  path=D2/stratum['proof'];assert sha(path)==stratum['proof_sha256'];seed=read(path)
  for i,r in enumerate(seed['raw_candidates']):rows.append(r);bindings.append(dict(proof=str(path.relative_to(D2)),proof_sha256=sha(path),index=i))
assert len(rows)==domain['maximal_flags']==755
oldpath=D2/'results/rank2-seed-normalized-bases.json';old=read(oldpath)
def key(raw):return tuple(raw['logical_rows']),raw['k'],raw['intrinsic_k']
known={}
for tag,members in old['groups'].items():
 for item in members:
  raw=old['raw'][item['candidate']];bridge.check_basis(raw,tag,item['physical_basis']);known[key(raw)]=(tag,item['physical_basis'])
matched=[known.get(key(raw))for raw in rows];missing=[i for i,v in enumerate(matched)if v is None]
common=[]
for start in range(0,len(missing),32):common.extend(bridge.match_batch([rows[i]for i in missing[start:start+32]]))
abstract=[]
for i,(tag,basis)in zip(missing,common,strict=True):
 bridge.check_basis(rows[i],tag,basis);q=int(tag.split('_')[0]);words=[int(tag.split('_')[1][j:j+16],16)for j in range(0,len(tag.split('_')[1]),16)];abstract.append((q,words))
answers=native(D2/'verification/intrinsic_normalization/normalize',abstract);unbounded=[]
for i,(q,words),answer,(_,basis)in zip(missing,abstract,answers,common,strict=True):
 assert answer['q']==q
 if not answer['bounded']:unbounded.append(i);continue
 assert image(q,words,answer['basis'])==answer['words'];tag=str(q)+'_'+''.join(f'{w:016x}'for w in answer['words']);physical=[]
 for word in answer['basis']:
  v=0
  for j,b in enumerate(basis):
   if word>>j&1:v^=b
  physical.append(v)
 bridge.check_basis(rows[i],tag,physical);matched[i]=(tag,physical)
groups={}
for i,result in enumerate(matched):
 if result is None:assert i in unbounded;continue
 tag,basis=result;bridge.check_basis(rows[i],tag,basis);groups.setdefault(tag,[]).append(dict(candidate=i,physical_basis=basis))
priorpath=D2/'results/verified-named-nonalternating-28-29-31-33.json.gz';prior=json.loads(gzip.decompress(priorpath.read_bytes()));assert prior['status']=='PASS'
report=dict(schema='d2-complete-rank2-maximal-normalized-bases-v1',status='PASS',seed_domain_sha256=sha(domain_path),prior_partial_normalization_sha256=sha(oldpath),producer_sha256=sha(Path(__file__).resolve()),native_sha256=sha(D2/'verification/intrinsic_normalization/normalize'),native_source_sha256=sha(D2/'verification/intrinsic_normalization/normalize.cpp'),group_worker_sha256=sha(bridge.WORKER),group_build_sha256=sha(bridge.WORKER.with_suffix('.build.json')),replay_sha256=sha(D2/'verification/intrinsic_normalization/independent_audit.py'),prior_dictionary_sha256=sha(priorpath),raw=rows,bindings=bindings,groups=groups,unbounded_candidate_indices=unbounded,known_original_ids={tag:prior['bounded'][tag]for tag in groups if tag in prior['bounded']},scope='Complete maximal-seed tensor grouping with explicitly replayed bases. Descendants and widths are separate; unbounded cases have no invented identity.')
out=D2/'results/rank2-all-maximal-normalized-bases.json';assert not out.exists();out.write_text(json.dumps(report,separators=(',',':'))+'\n');print('physical',len(rows),'classes',len(groups),'known',len(report['known_original_ids']),'fallback',unbounded,flush=True)
