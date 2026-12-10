"""Elementary exact binary algebra for the isolated rank-two gluing solver."""
from itertools import combinations_with_replacement

def rref(rows):
 pivots={}
 for row in rows:
  for bit in sorted(pivots):
   if row>>bit&1:row^=pivots[bit]
  if row:
   bit=(row&-row).bit_length()-1
   for old in pivots:
    if pivots[old]>>bit&1:pivots[old]^=row
   pivots[bit]=row
 return [pivots[b]for b in sorted(pivots)]
def rank(rows):return len(rref(rows))
def combine(rows,word):
 result=0
 for i,row in enumerate(rows):
  if word>>i&1:result^=row
 return result
def complement(rows,base):
 full=rref(base);out=[]
 for row in rows:
  if rank(full+[row])>len(full):full=rref(full+[row]);out.append(row)
 return out

def nullspace(rows,n):
 equations=rref(rows);pivots=[(v&-v).bit_length()-1 for v in equations];out=[]
 for free in range(n):
  if free in pivots:continue
  row=1<<free
  for pivot,value in zip(pivots,equations):
   if value>>free&1:row|=1<<pivot
  out.append(row)
 return out

def minimum_weight(rows):
 words=[0]
 for row in rows:words +=[v^row for v in words]
 return min(v.bit_count()for v in words if v)

def symplectic_quotient(D,n):
 C=nullspace(D,n);basis=complement(C,D);out=[]
 while basis:
  u=basis.pop(0);index=next(j for j,v in enumerate(basis)if(u&v).bit_count()%2);v=basis.pop(index)
  basis=[w^(u if(w&v).bit_count()%2 else 0)^(v if(w&u).bit_count()%2 else 0)for w in basis]
  out.extend([u,v])
 assert len(out)==n-2*len(D)
 assert all((a&b).bit_count()%2==int(i//2==j//2 and i!=j)for i,a in enumerate(out)for j,b in enumerate(out))
 assert rank(D+out)==len(D)+len(out)
 return out

def symplectic_form(a,b,t):return sum(((a>>(2*i)&1)*(b>>(2*i+1)&1))^((a>>(2*i+1)&1)*(b>>(2*i)&1))for i in range(t))%2

def sp2():
 result=[]
 for a in range(1,4):
  for b in range(1,4):
   if symplectic_form(a,b,1):result.append([a,b])
 assert len(result)==6
 return result

def embed(word,positions):return sum((word>>i&1)<<p for i,p in enumerate(positions))
def intrinsic(rows):
 pairs=[a&b for a,b in combinations_with_replacement(rows,2)]
 return rank(sum(((r&p).bit_count()%2)<<i for i,p in enumerate(pairs))for r in rows)
