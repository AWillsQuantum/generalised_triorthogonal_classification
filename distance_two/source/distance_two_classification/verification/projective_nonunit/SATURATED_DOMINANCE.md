# Conditional Pareto coverage of saturated nonunit protocols

Let the ambient input length n be even. Let H be a binary check space of rank r>=2 whose coordinate support is all n positions, and let R contain H with full row rank N=n/2. Require the mixed moment condition h·(a*b)=0 for every h in H and a,b in R, projective full physical columns, and a nonzero output tensor. Write k=N-r for the number of physical logical rows and q<=k for the intrinsic output dimension. The distance comparison is at **exact distance two**.

The [maximum-N theorem](../selfdual_descent/MAXIMUM_N.md) proves that R is a direct sum of self-dual codes on its nonzero check-syndrome fibres. Consequently R is self-orthogonal and its logical trilinear tensor is alternating: T(x,x,y)=x·y=0. No assumption that the all-ones vector already belongs to H is needed.

The [strict even-length unit reduction](../alternating_reduction/STRICT_EVEN.md), with [its underlying construction](../alternating_reduction/PROOF.md), gives an equivalent nonzero output at exact distance two with

    n' <= n-2,     N' = w' = q+1 <= k+1 <= N-1.

The original width obeys w>=k+1. Indeed, R⊂H^⊥ and full support of H prevent a coordinate unit from belonging to R. Deleting the last processed coordinate therefore leaves full R rank N; the inclusive final cut has nonzero suffix check rank one, giving width N+1-r=k+1. Thus w'<=w, while both input count and full footprint decrease. Every protocol under these hypotheses is strictly Pareto-dominated for its own CNOT+S output class and fixed distance.

For length 30 this applies only to **N=15** nonunit strata, including rank-two physical k=13. It does not exclude smaller-N rank-two branches, does not assert their output tensors are alternating, and does not assert any physical or isotropic census is empty.

This supplies a conditional Pareto-coverage certificate. Admitting it into a completed classification through length 30 requires complete earlier Pareto coverage through length 28 for the relevant output classes, with their unit-check tasks, equivalences and optimal footprints certified. At the time of this note, that dependency remains outstanding for parts of the length-28 unit sector. The corollary alone therefore does **not** complete those length-30 tasks or raise the certified cutoff. A later admission should bind this note and the completed shorter-length certificate explicitly; the original census and task manifests remain unchanged.
