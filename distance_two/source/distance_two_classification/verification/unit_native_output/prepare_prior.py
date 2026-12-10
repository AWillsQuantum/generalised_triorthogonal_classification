"""Preserve every certified prior alternating-q11 ID and exact minimum cost."""
import hashlib,importlib.util,json,pathlib
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 prior=D/'results/frontier-through29.json';identity=D/'results/unit-mid-q11-v1/identity.json';supplement=H/'prior_registry/audit.json';audit=json.loads(supplement.read_bytes());old=json.loads(identity.read_bytes());assert audit['status']=='PASS'and audit['complete_alternating_registry_classes']==44707
 for path,digest in audit['evidence'].items():assert sha(D/path)==digest
 tags={}
 for tag,c in old['classes'].items():assert c['output_id']not in tags;tags[c['output_id']]=tag
 for tag,c in audit['added'].items():assert c['output_id']not in tags;tags[c['output_id']]=tag
 assert len(tags)==44707
 parser=D/'baseline/indexed_domain/json_stream.py';spec=importlib.util.spec_from_file_location('prior_stream',parser);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 dest=H/'prior_registry/retained';dest.mkdir(exist_ok=False);seen=set();disjoint=[];index=0;costs={}
 with(dest/'prior.jsonl').open('x')as out:
  for kind,key,p in mod.object_events(prior):
   if kind!='item'or key!='protocols':continue
   ordinal=index;index+=1
   if p['intrinsic_k']!=11:continue
   pos=0;alternating=True
   for i in range(11):
    for _ in range(i+1):
     if(p['output_words'][pos//64]>>(pos%64))&1:alternating=False
     pos+=1
    pos+=i*(i-1)//2
   if not alternating:disjoint.append(p['output_id']);continue
   label=p['output_id'];assert label in tags and label not in seen and p['n']<=29 and p['N']==p['w']==12 and p['d_Z']==2;seen.add(label);costs[p['n']]=costs.get(p['n'],0)+1
   value=dict(output_id=label,n=p['n'],N=12,w=12,d_Z=2,intrinsic_k=11,normalization_tag=tags[label],witness=dict(kind='prior-frontier-record',frontier_sha256=sha_prior,protocol_ordinal=ordinal))
   out.write(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n')
 assert seen==set(tags)and len(disjoint)==50 and set(disjoint)==set(audit['nonalternating_disjoint_ids'])
 result=dict(schema='d2-alternating11-prior-retention-v1',status='PASS',maximum_prior_length=29,classes=len(seen),costs_by_input_length=costs,N=12,w=12,prior_jsonl_sha256=sha(dest/'prior.jsonl'),prior_frontier_sha256=sha_prior,identity_sha256=sha(identity),registry_audit_sha256=sha(supplement),source_sha256=sha(pathlib.Path(__file__).resolve()),parser_sha256=sha(parser),scope='All previously certified alternating intrinsic11 primary IDs survive, including classes absent from the selected or complete length30 physical corpus. Witness ordinals refer to the original pinned through29 frontier;50 nonalternating classes are disjoint and are not part of this sector.')
 (dest/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':
 sha_prior=sha(D/'results/frontier-through29.json');main()
