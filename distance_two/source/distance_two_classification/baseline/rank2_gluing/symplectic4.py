"""Enumerate all720 symplectic basis matrices in the standard four-space."""
def form(a,b):return ((a&5)&((b>>1)&5)).bit_count()%2^(((a>>1)&5)&(b&5)).bit_count()%2
def matrices():
 out=[]
 for a in range(1,16):
  for b in range(1,16):
   if not form(a,b):continue
   ortho=[c for c in range(1,16)if not form(c,a)and not form(c,b)]
   for c in ortho:
    for d in ortho:
     if form(c,d):out.append([a,b,c,d])
 assert len(out)==720 and len({tuple(v)for v in out})==720
 return out
