"""Independent explicit-basis replay and complete ordinary-receipt comparison."""
import hashlib,itertools,json,pathlib,sys
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def rank(vs):
 p={}
 for x in vs:
  while x:
   b=(x&-x).bit_length()-1
   if b not in p:p[b]=x;break
   x^=p[b]
 return len(p)
def combine(vs,x):
 y=0
 for i,v in enumerate(vs):
  if x>>i&1:y^=v
 return y
def words(rows):
 bits=[]
 for c,v in enumerate(rows):
  bits.append(v.bit_count()%2)
  bits.extend((u&v).bit_count()%2 for u in rows[:c])
  bits.extend((rows[a]&rows[b]&v).bit_count()%2 for a in range(c) for b in range(a+1,c))
 return [sum(v<<j for j,v in enumerate(bits[i:i+64])) for i in range(0,len(bits),64)]
def replay(raw,tag,basis):
 q,text=tag.split('_');q=int(q);expected=[int(text[i:i+16],16) for i in range(0,len(text),16)];rows=raw['logical_rows']
 assert q==raw['intrinsic_k'] and len(basis)==q and rank(basis)==q and all(0<v<1<<len(rows) for v in basis)
 products=[u&v for u,v in itertools.combinations_with_replacement(rows,2)]
 slices=[sum(((v&p).bit_count()%2)<<j for j,p in enumerate(products)) for v in rows]
 assert rank(slices)==q and rank([combine(slices,v) for v in basis])==q
 assert words([combine(rows,v) for v in basis])==expected

def main():
 directory=D2/'results/laptop/projective30-r5plus-bridge-final';old=D2/'results/laptop/projective30-r5plus-resolved'
 publication=next(directory.glob('publication-*.json'));report=read(publication);assert report['status']=='PASS' and report['resolved_tasks']==3853 and report['resolved_candidates']==2669
 anchors=set();candidate_count=0;receipts={}
 for number,claim in report['receipts'].items():
  path=directory/f'bridge-task-{int(number):08}.json';assert sha(path)==claim['sha256'];doc=read(path)
  reference=old/f'projective-task-{int(number):06}.json';prior=read(reference)
  assert doc['schema']=='d2-explicit-tensor-projective-task-v1'
  for field in ('task','domain_sha256','raw_level_sha256','capture_proof_sha256','projective_census','candidates'):assert doc[field]==prior[field]
  f,digest=doc['tensor_basis_evidence'];assert sha(D2/f)==digest;members=read(D2/f)['members'];assert len(members)==len(doc['candidates'])==claim['candidates']
  for raw,(tag,basis),(widthfile,wdigest) in zip(doc['candidates'],members,doc['width_evidence'],strict=True):
   replay(raw,tag,basis);candidate_count+=1;af,ah=doc['tensor_anchor_evidence'][tag];assert sha(D2/af)==ah
   assert sha(D2/widthfile)==wdigest
   anchor=read(D2/af);assert anchor['context']==doc['context'] and anchor['tag']==tag
   for name in ('intrinsic_k','canonicalization','output_words'):assert raw[name]==anchor['result'][name]
   if af in anchors:continue
   anchors.add(af)
   if anchor['kind']=='verified-registry':
    entry=anchor['registry_anchor'];registry=D2/'baseline/tensor_bridge'/anchor['registry'];assert sha(registry)==anchor['registry_sha256'];assert read(registry)['groups'][tag]==entry
    p=read(D2/'results'/entry['source'])['protocols'][entry['index']];physical=dict(logical_rows=[int(s[::-1],2) for s in p['generator_matrix_rows'][:p['k']]],intrinsic_k=p['intrinsic_k'])
    replay(physical,tag,entry['basis'])
    for name in ('intrinsic_k','canonicalization','output_words','output_id'):assert p[name]==entry[name]
   else:
    assert anchor['kind']=='direct-legacy-canonicalization';replay(anchor['raw'],tag,anchor['basis']);cache=(D2/af).parent/'direct-canonical.json';assert sha(cache)==anchor['canonical_cache_sha256'] and read(cache)['result']==anchor['result']
  receipts[number]=dict(old_sha256=sha(reference),new_sha256=sha(path))
 assert candidate_count==2669
 output=dict(schema='d2-independent-projective-n30-tensor-bridge-audit-v1',passed=True,tasks=3853,candidates=candidate_count,distinct_anchors=len(anchors),publication_sha256=sha(publication),resolver_sha256=sha(D2/'baseline/projective_intervals/resolve30_bridge.py'),verifier_sha256=sha(__file__),receipts=receipts,scope='Every complete high-rank n30 scientific receipt equals the ordinary canonicalizer/width result. Every common tensor basis and every anchor basis are independently replayed; exact old legacy canonicalization is inherited from the bound direct or published source.')
 target=H/'bridge30-independent-audit.json';data=(json.dumps(output,sort_keys=True,separators=(',',':'))+'\n').encode()
 if target.exists():assert target.read_bytes()==data
 else:target.write_bytes(data)
 print(json.dumps({k:v for k,v in output.items() if k!='receipts'}))
if __name__=='__main__':main()
