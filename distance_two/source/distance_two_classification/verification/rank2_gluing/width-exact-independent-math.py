"""Exhaustive independent permutation test on every full-support rank2 flag n<=5."""
import hashlib,importlib.util,itertools,json,pathlib,time
HERE=pathlib.Path(__file__).resolve().parent;D=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 source=D/'baseline/rank2_gluing/normalization/width_exact.py';spec=importlib.util.spec_from_file_location('candidate_width',source);candidate=importlib.util.module_from_spec(spec);spec.loader.exec_module(candidate)
 begun=time.monotonic();counts={};widths={}
 for n in range(2,6):
  levels=[{(0,)}]
  for r in range(1,n+1):levels.append({tuple(sorted(set(C)|{c^v for c in C}))for C in levels[-1]for v in range(1,1<<n)if v not in C})
  spaces=[set(C)for level in levels for C in level];flags=0
  for H in map(set,levels[2]):
   if set().union(*({j for j in range(n)if v>>j&1}for v in H))!=set(range(n)):continue
   checks=[];old={0}
   for v in sorted(H):
    if v not in old:checks.append(v);old|={x^v for x in tuple(old)}
   for R in spaces:
    if not H<=R:continue
    logical=[];old=H.copy()
    for v in sorted(R):
     if v not in old:logical.append(v);old|={x^v for x in tuple(old)}
    rankR={m:len({v&m for v in R}).bit_length()-1 for m in range(1<<n)};rankH={m:len({v&m for v in H}).bit_length()-1 for m in range(1<<n)}
    def peak(order):
     prefix=0;suffix=(1<<n)-1;w=0
     for j in order:prefix|=1<<j;w=max(w,rankR[prefix]+rankH[suffix]-2);suffix^=1<<j
     return w
    minimum=min(map(peak,itertools.permutations(range(n))));result=candidate.exact(n,checks,logical)
    assert minimum==result['w']==peak([j-1 for j in result['order_1based']]);flags+=1;widths[minimum]=widths.get(minimum,0)+1
  counts[n]=flags
 output=HERE/'width-exact-independent-math-review.json';assert not output.exists();output.write_text(json.dumps(dict(schema='d2-independent-width-theorem-review-v1',status='PASS',checks='Exhaustive all coordinate orders, every full-support rank2 H contained in every binary space R, n2..5; independent set-of-codewords rank calculations.',flags_by_length=counts,total_flags=sum(counts.values()),width_counts=widths,proof_review='Sufficiency uses a nonzero restriction-kernel word supported in one syndrome fibre. Necessity uses the inclusive last rotation outside the final fibre, whose suffix check rank is exactly2. Full support and rank2 ensure that rotation exists. Therefore w=N−1 iff some outside-fibre restriction drops rank, otherwise w=N.',scope='General linear flags; applications separately validate protocol hypotheses and exact distance2.',sources={str(source.relative_to(D)):sha(source),str(pathlib.Path(__file__).resolve().relative_to(D)):sha(pathlib.Path(__file__))},evidence={str(p.relative_to(D)):sha(p)for p in(D/'baseline/rank2_gluing/normalization/WIDTH_THEOREM.md',HERE/'width-exact-controls.json')},seconds=time.monotonic()-begun),indent=2)+'\n');print(output,sum(counts.values()))
if __name__=='__main__':main()
