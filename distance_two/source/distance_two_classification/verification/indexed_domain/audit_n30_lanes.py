"""Independent read-only SQL/task reconstruction for the complete nonunit n30 lanes."""
import collections,hashlib,json,pathlib,sqlite3
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def rank(vs):
 piv={}
 for v in vs:
  while v:
   b=(v&-v).bit_length()-1
   if b not in piv:piv[b]=v;break
   v^=piv[b]
 return len(piv)
def main():
 ix=D2/'baseline/indexed_domain/validation30';pr=D2/'baseline/indexed_domain/proofs30'
 ip='13fb38d303aec5b49b10207648f59d93f511e3e2798de6e2be9a61a8bc5fe55d';pp='378295423491709d507925126594d4a70f787db528e24d142cd4f9f3c89ef90f'
 assert sha(ix/'index.json')==ip and sha(pr/'index.json')==pp
 im=read(ix/'index.json');pm=read(pr/'index.json')
 assert sha(ix/im['database_file'])==im['database_sha256'] and sha(pr/pm['database_file'])==pm['database_sha256']
 domain=sqlite3.connect('file:'+str(ix/im['database_file'])+'?mode=ro',uri=True)
 proof=sqlite3.connect('file:'+str(pr/pm['database_file'])+'?mode=ro',uri=True)
 expected={};checks={};rank_counts=collections.Counter();task_counts=collections.Counter()
 for ordinal,cid,start,stop,mask,qdim in proof.execute('SELECT ordinal,check_id,task_start,task_stop,retained_mask,quotient_dimension FROM proofs WHERE retained_mask!=0 ORDER BY ordinal'):
  a,b,body=domain.execute('SELECT task_start,task_stop,body FROM checks WHERE ordinal=?',(ordinal,)).fetchone();h=json.loads(body)
  assert (a,b)==(start,stop) and h['id']==cid and stop-start==15-h['r'] and h['n']==30
  rows=h['check_rows'];r=h['r'];assert len(rows)==r==rank(rows) and all(0<v<1<<30 for v in rows)
  if r==1:continue
  e=rows+[x&y for i,x in enumerate(rows) for y in rows[i+1:]]
  assert 30-r-rank(e)==qdim
  ts=[]
  for k in range(1,stop-start+1):
   if mask>>(k-1)&1:
    t=dict(index=start+k-1,check_space_id=cid,n=30,r=r,k=k,check_rows=rows,supported=k<=im['supported_logical_dimension'])
    assert t['supported'] and k+r<=15;expected[t['index']]=t;ts.append(t)
  checks[cid]=(ordinal,qdim,ts);rank_counts[r]+=1;task_counts[r]+=len(ts)
 pubs=[D2/'baseline/projective_intervals/domain30/publication.json',D2/'baseline/projective_intervals/domain30-wide/publication.json']
 seen={};seenchecks=set();counts={};hashes={}
 for file in pubs:
  pub=read(file);hashes[str(file.relative_to(D2))]=sha(file)
  assert pub['index_manifest_sha256']==ip and pub['proof_manifest_sha256']==pp and pub['domain_sha256']==im['scientific_domain_sha256']
  entries=pub.get('lanes') or {'laptop-wide':dict(path=str(file.parent/'laptop.json'),sha256=pub['lane_sha256'])}
  count=groups=0
  for lane,entry in entries.items():
   path=file.parent/pathlib.Path(entry['path']).name;assert sha(path)==entry['sha256'];hashes[str(path.relative_to(D2))]=sha(path)
   value=read(path);assert value['domain_sha256']==im['scientific_domain_sha256'] and value['index_manifest_sha256']==ip and value['proof_manifest_sha256']==pp
   ln=0
   for g in value['groups']:
    cid=g['check_space_id'];assert cid not in seenchecks;seenchecks.add(cid)
    ordinal,qdim,ts=checks[cid]
    assert g['check_ordinal']==ordinal and g['quotient_dimension']==qdim and g['tasks']==ts
    for t in g['tasks']:
     assert t==expected[t['index']] and t['index'] not in seen;seen[t['index']]=t;ln+=1
    groups+=1
   counts[lane]=dict(groups=len(value['groups']),tasks=ln);count+=ln
  assert count==pub['selected_tasks'] and groups==pub['selected_groups']
 assert seen==expected and seenchecks==set(checks) and len(seen)==7409 and len(seenchecks)==1032
 out=dict(schema='d2-independent-n30-nonunit-lanes-v1',passed=True,unique_tasks=len(seen),unique_check_spaces=len(seenchecks),groups_by_rank=dict(rank_counts),tasks_by_rank=dict(task_counts),lanes=counts,input_sha256=hashes,index_manifest_sha256=ip,proof_manifest_sha256=pp,domain_sha256=im['scientific_domain_sha256'],verifier_sha256=sha(__file__),scope='Exact disjoint union of all retained n30 rank>=2 tasks from the externally pinned complete proof index; no new proof exclusions or full isotropic census are asserted.')
 path=H/'n30-nonunit-lanes-audit.json';data=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
 if path.exists():assert path.read_bytes()==data
 else:path.write_bytes(data)
 print(json.dumps(out))
if __name__=='__main__':main()
