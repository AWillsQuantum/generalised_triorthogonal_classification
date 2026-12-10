"""Independent exhaustive labelled-code check for the length4/6 fibre obstruction."""
from pathlib import Path
import collections,hashlib,json

def rref(rows):
 rows=list(rows);out=[]
 for bit in range(max(rows,default=0).bit_length()):
  pivot=next((v for v in rows if v>>bit&1),None)
  if pivot is None:continue
  rows.remove(pivot);rows=[v^pivot if v>>bit&1 else v for v in rows]
  out=[v^pivot if v>>bit&1 else v for v in out];out.append(pivot)
 return tuple(out)

def span(rows):
 out=[0]
 for v in rows:out.extend(x^v for x in out[:])
 return out

def audit(m):
 unit=(1<<m)-1;seen={rref([unit])};front=list(seen)
 while front:
  basis=front.pop();vectors=set(span(basis))
  for v in range(1,1<<m):
   if v in vectors or v.bit_count()%2 or any((v&w).bit_count()%2 for w in basis):continue
   child=rref((*basis,v))
   if child not in seen:seen.add(child);front.append(child)
 good=[b for b in seen if min(v.bit_count()for v in span(b)if v)>=4]
 assert good==[(unit,)]
 return dict(m=m,labelled_selforthogonal_unit_codes=len(seen),dimensions=dict(collections.Counter(map(len,seen))),projective_maximal_fibre_dual_codes=[list(b)for b in good],forced_common_half_rank=m//2-1)

if __name__=='__main__':
 out=Path(__file__).with_name('small-fibres-audit.json');assert not out.exists()
 report=dict(schema='d2-independent-rank2-small-fibre-obstruction-v1',passed=True,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),fibres=[audit(4),audit(6)],proof='A projective R extends at fixed common rank2t to a maximal gluing. Each dual block code D contains its unit, is selforthogonal, has dimension m/2-t and no weight2. Exhaustive labelled enumeration at m4,6 permits only D=<unit>, forcing t1 and t2 respectively. A single R cannot have both, so any three-fibre rank2 H containing lengths4 and6 admits no projective protocol at any logical dimension.',scope='Three nonzero syndrome fibres, full-support rank2 H; this is a mathematical emptiness criterion, independent of a prefix enumeration. No production exclusion mask is changed.')
 out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
