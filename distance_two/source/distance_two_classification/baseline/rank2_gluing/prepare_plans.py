"""Bind t=1 maximal common-rank seed plans to the original n28/n30 tasks."""
import hashlib,json
from collections import defaultdict
from pathlib import Path
from catalogues import packed,publish,sha
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
def entry(task):
 fibres=defaultdict(list)
 for j in range(task['n']):fibres[sum((row>>j&1)<<i for i,row in enumerate(task['check_rows']))].append(j)
 assert 0 not in fibres
 if len(fibres)!=3:return None
 assert all(len(v)%2==0 for v in fibres.values())
 return dict(task=task,fibres=[fibres[k]for k in sorted(fibres)],t=1)
def main():
 out=HERE/'plans';out.mkdir(exist_ok=True)
 p=D2/'baseline/tasks27-28.json';domain=json.loads(p.read_bytes());tasks=[t for t in domain['tasks']if t['n']==28 and t['r']==2 and t['k']==11]
 rows=[e for t in tasks if(e:=entry(t))];publish(out/'n28-t1.json',dict(schema='d2-rank2-gluing-seed-plan-v1',n=28,t=1,groups=rows,source_sha256={str(p.relative_to(D2)):sha(p)},producer_sha256=sha(Path(__file__))))
 tasks=[];sources={}
 for name in ('engaging_rank2','perlmutter_rank2'):
  p=D2/'baseline/projective_intervals/domain30'/f'{name}.json';sources[str(p.relative_to(D2))]=sha(p)
  tasks.extend(t for g in json.loads(p.read_bytes())['groups']for t in g['tasks']if t['k']==12)
 rows=[e for t in tasks if(e:=entry(t))];publish(out/'n30-t1.json',dict(schema='d2-rank2-gluing-seed-plan-v1',n=30,t=1,groups=rows,source_sha256=sources,producer_sha256=sha(Path(__file__))))
 print('n28',len(json.loads((out/'n28-t1.json').read_bytes())['groups']),'n30',len(rows))
if __name__=='__main__':main()
