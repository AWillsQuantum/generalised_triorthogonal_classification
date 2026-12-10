"""Exact schedule widths and independent physical schedule replay for all seeds."""
import hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline'));from run import solve_width
sys.path.insert(0,str(D2/'verification/rank2_gluing'));from audit_union import rank,physical
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=D2/'results/rank2-all-maximal-normalized-bases.json';document=json.loads(source.read_bytes());rows=document['raw'];answers=[]
for index,row in enumerate(rows):
 n,k,r=row['n'],row['k'],row['r'];masks=row['logical_rows']+row['check_rows'];matrix=[format(v,f'0{n}b')[::-1]for v in masks]
 B,q=physical(n,row['check_rows'],row['logical_rows']);assert B>0 and q==row['intrinsic_k']
 w,schedule=solve_width(matrix,k);order=schedule['order_1based'];assert sorted(order)==list(range(1,n+1))
 prefix=0;suffix=(1<<n)-1;live=[]
 for column in order:
  bit=1<<(column-1);prefix|=bit;live.append(rank(v&prefix for v in masks)+rank(v&suffix for v in masks[k:])-r);suffix^=bit
 assert live==schedule['live_rows'] and max(live)==w==schedule['width']
 permuted=[sum(((v>>(column-1))&1)<<j for j,column in enumerate(order))for v in masks];execution=[int(s[::-1],2)for s in schedule['rows_in_execution_order']]
 assert rank(execution)==k+r and rank(execution+permuted)==k+r and rank(execution[k:]+permuted[k:])==r
 literal=[sum((v&-v).bit_length()-1<=j and(i<k or j<v.bit_length())for i,v in enumerate(execution))for j in range(n)]
 assert literal==live
 answers.append(dict(index=index,N=k+r,w=w,generator_matrix_rows=matrix,schedule=schedule))
out=D2/'results/rank2-all-maximal-widths.json';assert not out.exists();out.write_text(json.dumps(dict(schema='d2-complete-rank2-maximal-widths-v1',status='PASS',raw_source_sha256=sha(source),candidates=answers,source_sha256={str(p.relative_to(D2.parent)):sha(p)for p in(Path(__file__).resolve(),D2/'baseline/run.py',D2.parent/'research/verification/width.py',D2/'verification/rank2_gluing/audit_union.py')},scope='Exact schedule optimization for each of the 755 maximal physical flags, with independent rank-profile and literal-live-row replay. No claim about descendant or global Pareto completeness.'),separators=(',',':'))+'\n');print(len(answers),sorted(set((rows[v['index']]['k'],v['w'])for v in answers)))
