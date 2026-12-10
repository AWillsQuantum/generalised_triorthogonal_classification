"""Exact simultaneous quotient action on pairs of symplectic gluing maps."""
from collections import deque
from algebra import combine
from symplectic4 import matrices as sp4
from algebra import sp2

def compose(A,B):return tuple(combine(B,row)for row in A)
def subgroup(q,generators):
 identity=tuple(1<<i for i in range(q));seen={identity};queue=[identity]
 for A in queue:
  for B in generators:
   C=compose(A,B)
   if C not in seen:seen.add(C);queue.append(C)
 return seen

def right_cosets(group,generators,expected_order):
 lookup={v:i for i,v in enumerate(group)};labels=[-1]*len(group);representatives=[]
 for first,A in enumerate(group):
  if labels[first]>=0:continue
  label=len(representatives);representatives.append(A);queue=[first];labels[first]=label
  for i in queue:
   for g in generators:
    j=lookup[compose(group[i],g)]
    if labels[j]<0:labels[j]=label;queue.append(j)
    else:assert labels[j]==label
  assert len(queue)==expected_order
 assert len(representatives)*expected_order==len(group)
 return representatives,{A:labels[i]for i,A in enumerate(group)}

def representatives(actions):
 q=len(actions[0]['quotient_basis']);assert q in(2,4) and all(len(v['quotient_basis'])==q for v in actions)
 group=sorted(tuple(v)for v in(sp2()if q==2 else sp4()));assert len(set(group))==len(group)
 for a in actions:
  assert len(subgroup(q,a['quotient_generators']))==a['quotient_image_order']
 # A maps source coefficients to target coefficients as row vectors.
 # Target automorphisms multiply A on the right; source automorphisms
 # multiply both maps on the left, with the SAME source element.
 reps2,cosets2=right_cosets(group,actions[1]['quotient_generators'],actions[1]['quotient_image_order'])
 reps3,cosets3=right_cosets(group,actions[2]['quotient_generators'],actions[2]['quotient_image_order'])
 permutations=[]
 for g in actions[0]['quotient_generators']:
  p2=[cosets2[compose(g,A)]for A in reps2];p3=[cosets3[compose(g,A)]for A in reps3]
  assert len(set(p2))==len(p2) and len(set(p3))==len(p3);permutations.append((p2,p3))
 width=len(reps3);seen=bytearray(len(reps2)*width);answer=[];total=0
 for first in range(len(seen)):
  if seen[first]:continue
  seen[first]=1;queue=[first]
  for x in queue:
   a,b=divmod(x,width)
   for p2,p3 in permutations:
    y=p2[a]*width+p3[b]
    if not seen[y]:seen[y]=1;queue.append(y)
  a,b=divmod(first,width);multiplicity=len(queue)*actions[1]['quotient_image_order']*actions[2]['quotient_image_order'];total+=multiplicity
  answer.append(dict(first=list(reps2[a]),second=list(reps3[b]),labelled_pairs=multiplicity))
 assert total==len(group)**2 and all(seen)
 return dict(q=q,group_order=len(group),target_coset_counts=[len(reps2),len(reps3)],representatives=answer,pair_count=total)
