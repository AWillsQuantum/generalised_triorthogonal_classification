"""Exact rank-two compressed width via single-syndrome shortening."""
def rank(rows):
 p={}
 for x in rows:
  while x:
   b=x.bit_length()-1
   if b in p:x^=p[b]
   else:p[b]=x;break
 return len(p)
def exact(n,checks,logical):
 r=len(checks);N=r+len(logical);rows=logical+checks
 assert r==rank(checks)==2 and rank(rows)==N and all(0<=v<1<<n for v in rows)
 fibres={}
 for j in range(n):
  s=sum((h>>j&1)<<i for i,h in enumerate(checks));assert s;fibres[s]=fibres.get(s,0)|(1<<j)
 assert len(fibres)>=2;universe=(1<<n)-1;projections={s:rank(v&(universe^f)for v in rows)for s,f in fibres.items()}
 selected=next((s for s in sorted(fibres)if projections[s]<N),None)
 if selected is None:order=list(range(1,n+1));w=N
 else:
  f=fibres[selected];order=[j+1 for j in range(n)if not(f>>j&1)]+[j+1 for j in range(n)if f>>j&1];w=N-1
 return dict(N=N,w=w,selected_syndrome=selected,complement_ranks=projections,order_1based=order)
