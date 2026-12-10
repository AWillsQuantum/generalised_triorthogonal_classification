"""Explicit check-rank reduction and paired-column cancellation of q11 controls."""
import hashlib,json,sys
from collections import defaultdict,Counter
from itertools import combinations_with_replacement
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline'));from run import solve_width
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tensors(rows):return [(a&b&c).bit_count()%2 for a,b,c in combinations_with_replacement(rows,3)]
def compact(row,positions):return sum((row>>p&1)<<i for i,p in enumerate(positions))
source=D2/'results/laptop/projective30-high-original';out=D2/'results/constructed-n28-from-n30-high';out.mkdir(exist_ok=True)
records=[]
for path in sorted(source.glob('projective-task-*.json')):
 doc=json.loads(path.read_bytes())
 for idx,old in enumerate(doc['candidates']):
  H=old['check_rows'];L=old['logical_rows'];n=old['n'];k=old['k'];assert len(H)==3 and k==11
  synd=[sum((r>>j&1)<<i for i,r in enumerate(H))for j in range(n)];assert set(synd)=={1,2,3,4}
  # Kernel5 is absent. Coefficients2,5 span its annihilator; discarded rowH0 changes across merged fibres1,4.
  reducedH=[H[1],H[0]^H[2]];i=synd.index(1);j=synd.index(4)
  shift=sum(((row>>i^row>>j)&1)<<a for a,row in enumerate(L))
  changed=[row^(H[0] if shift>>a&1 else 0)for a,row in enumerate(L)];assert tensors(changed)==tensors(L)
  blocks=defaultdict(list)
  for col in range(n):blocks[sum((row>>col&1)<<a for a,row in enumerate(changed+reducedH))].append(col)
  keep=sorted(v[0]for v in blocks.values()if len(v)%2);cancel=[v for v in blocks.values()if len(v)%2==0]
  newL=[compact(row,keep)for row in changed];newH=[compact(row,keep)for row in reducedH]
  assert len(keep)==28 and sum(map(len,cancel))==2 and tensors(newL)==tensors(L)
  strings=[format(v,'028b')[::-1]for v in newL+newH];w,schedule=solve_width(strings,k)
  mult=Counter(sum((row>>col&1)<<a for a,row in enumerate(newH))for col in range(28))
  result={key:old[key]for key in ('intrinsic_k','canonicalization','output_words','output_id')}
  result.update(n=28,k=k,r=2,N=13,w=w,schedule=schedule,generator_matrix_rows=strings,logical_rows=newL,check_rows=newH,d_Z=2,error_coefficient=sum(m*(m-1)//2 for m in mult.values()))
  verify_matrix(result)
  records.append(dict(source_task=int(doc['task']['index']),source_candidate=idx,source_receipt_sha256=sha(path),old_cost=[30,old['N'],old['w']],new_cost=[28,13,w],projection_check_coefficients=[2,5],discarded_check_coefficients=1,logical_shift_coefficients=shift,cancelled_positions_1based=[[p+1 for p in v]for v in cancel],kept_positions_1based=[p+1 for p in keep],protocol=result))
report=dict(schema='d2-explicit-nonunit-shortening-witnesses-v1',status='PASS',source_sha256=sha(Path(__file__)),source_publication_sha256=sha(source/'publication.json'),witnesses=records,scope='Explicit witnesses only; no physical census or output-list completeness is asserted. Tensor coefficients are identical in the stated logical basis, so original GQ11 identities are retained.')
target=out/'witnesses.json';assert not target.exists();target.write_text(json.dumps(report,indent=2)+'\n');print([(r['source_task'],r['new_cost'])for r in records])
