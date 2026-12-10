"""Bind complete t2 seed plans for every three-fibre H containing size6."""
import json
from pathlib import Path
from catalogues import sha,read,publish
from prepare_plans import entry
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
for n in (28,30):
 sources={};tasks=[]
 if n==28:
  p=D2/'baseline/tasks27-28.json';sources[str(p.relative_to(D2))]=sha(p);tasks=[t for t in read(p)['tasks']if t['n']==28 and t['r']==2 and t['k']==10]
 else:
  for name in ('engaging_rank2','perlmutter_rank2'):
   p=D2/f'baseline/projective_intervals/domain30/{name}.json';sources[str(p.relative_to(D2))]=sha(p);tasks.extend(t for g in read(p)['groups']for t in g['tasks']if t['k']==11)
 groups=[]
 for task in tasks:
  g=entry(task)
  if g is None or 6 not in list(map(len,g['fibres'])):continue
  g['t']=2;g['fibres'].sort(key=lambda f:len(f)!=6);groups.append(g)
 out=HERE/f'plans/n{n}-t2-six.json';publish(out,dict(schema='d2-rank2-gluing-seed-plan-v1',n=n,t=2,groups=groups,source_sha256=sources,producer_sha256=sha(Path(__file__))))
 print(n,len(groups))
