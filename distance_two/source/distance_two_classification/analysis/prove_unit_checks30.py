"""Finite unconditional strict-dominance application to n30 rank2 H containing unit."""
import hashlib,json
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
base=D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json';audit=read(base);assert audit['passed'];evidence={str(base.relative_to(D2)):sha(base)};selected=[];all_indices=set()
for site in('engaging_rank2','perlmutter_rank2'):
 p=D2/f'baseline/projective_intervals/domain30/{site}.json';assert sha(p)==audit['input_sha256'][str(p.relative_to(D2))];lane=read(p);evidence[str(p.relative_to(D2))]=sha(p)
 for g in lane['groups']:
  for task in g['tasks']:assert task['index']not in all_indices;all_indices.add(task['index'])
  H=g['tasks'][0]['check_rows'];assert len(H)==2;unit=2**30-1;coefficient=next((b for b in range(1,4)if (H[0]if b&1 else 0)^(H[1]if b&2 else 0)==unit),None)
  if coefficient is None:continue
  assert H[0]!=H[1] and H[0]and H[1] and (H[0]|H[1])==unit
  labels=[sum((h>>j&1)<<i for i,h in enumerate(H))for j in range(30)];assert len(set(labels))==2 and 0 not in labels
  for t in g['tasks']:assert t['n']==30 and t['r']==2 and t['check_rows']==H and t['k']<=13
  selected.append(dict(check_space_id=g['check_space_id'],check_rows=H,unit_check_coefficients=coefficient,syndrome_multiplicities={str(s):labels.count(s)for s in sorted(set(labels))},tasks=g['tasks'],conclusion='No protocol in these retained tasks contributes a new Pareto point at input length30: every nonzero output has a strictly dominating projective exact-distance2 unit-check witness of length at most28.'))
assert len(selected)==4
for rel in('verification/alternating_reduction/PROOF.md','verification/alternating_reduction/STRICT_EVEN.md','verification/alternating_reduction/forced-pair-controls.json'):
 evidence[rel]=sha(D2/rel)
indices=sorted(t['index']for g in selected for t in g['tasks']);assert len(indices)==len(set(indices))
report=dict(schema='d2-finite-unit-containing-check-pareto-exclusions-v1',status='PASS',exact_distance=2,n=30,check_rank=2,domain_sha256=audit['domain_sha256'],index_manifest_sha256=audit['index_manifest_sha256'],proof_manifest_sha256=audit['proof_manifest_sha256'],groups=selected,task_indices=indices,task_count=len(indices),hypotheses=['Full-support rank2 H contains the physical unit.','R contains H, is full rank and projective, and obeys every mixed check tensor constraint.','Output is nonzero, equivalence is intrinsic tensor up to CNOT and S, and distance is exactly2.'],argument=['Linearity in the check argument gives T(1,a,b)=a dot b=0 for every a,b in R. Hence R is self-orthogonal and its induced logical tensor is alternating.','Rank2 H contains a nonconstant check. The reviewed strict-even reduction changes logical representatives by that check to force an equal column pair after replacing H by the unit, then cancels all paired columns. It preserves the output tensor and produces a projective exact-distance2 unit witness with n_prime<=28.','For intrinsic output dimension q<=k, the reduced witness has N_prime=w_prime=q+1. The original has N=k+2 and every literal schedule has w>=k+1. Thus n_prime<30, N_prime<N and w_prime<=w.','This is a constructive existence proof of strict dominance for every candidate, independent of whether earlier candidate inventory is already completely enumerated. A later contiguous frontier certification still separately requires complete shorter-length coverage.'],unconditional_no_new_length30_frontier_points=True,requires_earlier_inventory_complete_for_this_exclusion=False,claims_complete_earlier_inventory=False,full_isotropic_census_not_asserted=True,evidence=evidence,producer_sha256=sha(Path(__file__)))
out=D2/'results/n30-rank2-unit-containing-pareto-exclusions.json';assert not out.exists();out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(len(selected),len(indices),indices)
