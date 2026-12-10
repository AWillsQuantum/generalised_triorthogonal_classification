"""Exact rank-two H domain and maximal common-rank-two plan at length32."""
import json,sys
from collections import defaultdict
from pathlib import Path
from catalogues import sha,publish
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/indexed_domain'))
from domain import Domain
INDEX_SHA='73a7c959244a430c9e6ec75599f876ae5f5cb1317ac177f76e3397375840401e'
DOMAIN_SHA='acc3ec8e414cb964c215bb070b1aa83fa8a6b8cced1f63e16ad296f3ae373f99'
def main():
 directory=D2/'data/tasks32-indexed';groups=[];two=[];signatures=set();packets=[]
 with Domain(directory,DOMAIN_SHA,INDEX_SHA)as domain:
  for start,stop,body in domain.connection.execute('SELECT task_start,task_stop,body FROM checks WHERE r=2 ORDER BY ordinal'):
   check=json.loads(body);assert check['n']==32 and stop-start==14
   task=domain.lookup(start+12);assert task['k']==13 and task['r']==2 and task['supported']
   fibres=defaultdict(list)
   for j in range(32):fibres[sum((row>>j&1)<<i for i,row in enumerate(task['check_rows']))].append(j)
   assert 0 not in fibres and len(fibres)in(2,3)and all(len(f)%2==0 for f in fibres.values())
   signature=tuple(sorted(map(len,fibres.values())));assert signature not in signatures;signatures.add(signature)
   assert min((sum(len(f)for label,f in fibres.items()if(label&h).bit_count()%2)for h in(1,2,3)))>=8
   packets.append(domain.packet(task['index']))
   if len(fibres)==2:two.append(dict(task=task,sizes=signature,reason='Unit lies in H, so every output is alternating.'))
   else:groups.append(dict(task=task,fibres=[fibres[label]for label in sorted(fibres)],t=1))
 expected={(a,32-a)for a in range(8,17,2)}
 expected|={(a,b,32-a-b)for a in range(2,33,2)for b in range(a,33,2)if b<=32-a-b and a+b>=8}
 assert signatures==expected and len(groups)==19 and len(two)==5
 sources={str(p.relative_to(D2)):sha(p)for p in(Path(__file__),directory/'index.json',directory/'domain.sqlite',D2/'baseline/indexed_domain/domain.py',D2/'baseline/indexed_domain/json_stream.py')}
 plan=dict(schema='d2-rank2-gluing-seed-plan-v1',n=32,t=1,groups=groups,source_sha256=sources,producer_sha256=sha(Path(__file__)),scope='All19 three-fibre rank-two minweight8 check classes, including5 size-two-fibre cases with empty projective seed strata.')
 publish(HERE/'plan32.json',plan)
 publish(HERE/'domain32.json',dict(schema='d2-rank2-intrinsic13-domain-v1',status='PASS',index_manifest_sha256=INDEX_SHA,domain_sha256=DOMAIN_SHA,source_sha256=sources,packets=packets,signatures=sorted(signatures),two_fibre_alternating=two,three_fibre_count=19,size_two_fibre_count=sum(min(map(len,g['fibres']))==2 for g in groups),potential_projective_three_fibre_count=14,plan_sha256=sha(HERE/'plan32.json')))
 print('PASS24 H;19 three-fibre strata;5 immediate size-two obstructions;14 remaining.')
if __name__=='__main__':main()
