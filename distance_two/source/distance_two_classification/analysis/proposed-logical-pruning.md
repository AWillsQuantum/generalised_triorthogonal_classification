# Exact exclusions and scheduling for logical tasks at lengths 21–24

Five inexpensive tests certify that 5,148 of the 5,908 frozen logical tasks cannot contribute a projective, nonzero-output protocol. They leave 760 tasks. The original task manifest and native worker remain unchanged. This is a reduction of necessary work, not completion of the 760 surviving searches.

The input is `baseline/tasks21-24.json`, SHA256 `a4597fcc614fa85ad34972cacb5d140af4dea4324758d0ac5327ba6c5f7643cc`. The machine-readable certificates are `analysis/logical-pruning21-24.json`. The generator is `analysis/propose_logical_pruning.py`; the separate verifier is `analysis/verify_logical_pruning.py`, with its receipt in `analysis/logical-pruning21-24-verification.json`. The verifier uses different Gaussian elimination and independently checks all linear-combination witnesses, quotient dimensions and form ranks. It also binds each task's embedded check rows to its referenced check-space entry. An additional implementation by the mathematics agent is in `verification/pruning/independent_filters.py` and independently obtains the same 760 surviving tasks.

The independent regression in `verification/pruning/regression.json` checks all 103 complete censuses through length 16 and all 505 task receipts at lengths 18 and 20, with no false exclusion. Thirteen fresh small RREF enumerations also agree with the recorded raw weighted counts. These include a fibre-capacity case with 315 isotropic spaces and a unit-check q2 case with 864 projective spaces but no nonzero output, directly demonstrating why exclusions must preserve the distinctions between census meanings. The frozen certificate SHA256 is `bb3f4bcff4be623407b065e0a8ec3f12b7058d62e94fb202ffea79dbd14d80f3`. Compact selection `analysis/logical-survivors21-24.json` binds its 760 original indices to both this certificate and the manifest.

## Notation and exact tests

For check rows spanning (H\leq\mathbb F_2^n), let

\[
E=\langle h_a,h_a h_b:a<b\rangle,\qquad V=E^\perp,\qquad Q=V/H,\qquad d=\dim Q.
\]

Products of rows are componentwise. A logical subspace has dimension (q), and its rows lie in (V). A syndrome fibre contains all coordinate positions with the same check column. Each selected logical row contributes one label bit at every position in a fibre.

1. **An unavoidable collision.** If positions (i\ne j) have the same check syndrome and (e_i+e_j\in E), then every row of (V) takes equal values at (i,j). Their complete columns are equal in every logical extension. This excludes the entire check space for every (q). The certificate gives the two positions and the XOR coefficients expressing (e_i+e_j) in the ordered list of check rows and pair products. No logical orbit enumeration is needed.
2. **Fibre capacity.** A syndrome occurring (m>2^q) times cannot be assigned distinct (q)-bit labels. The certificate records the fibre positions. This can exclude a task even when all pairs can individually be separated by some row of (V).
3. **An alternating-form rank bound.** For (h\in H), (B_h(f,g)=\sum_i h_i f_i g_i) descends to (Q), since (V\perp\langle h_a h_b\rangle). It is alternating because (f\in V) implies (B_h(f,f)=h\cdot f=0). If its rank is (2t), a totally isotropic subspace has dimension at most (d-t): its projection to the nondegenerate quotient has dimension at most (t), while its intersection with the radical has dimension at most (d-2t). Thus (q>d-\operatorname{rank}(B_h)/2) excludes every isotropic (q)-space. The certificate supplies a quotient basis and a check-word combination realizing the rank; maximality is not needed for soundness but is independently verified. The zero form also yields the (q>d) exclusion.
4. **An even logical line.** If (q=1) and the unit vector belongs to (E), every allowed logical row has even weight. Its only cubic tensor coefficient is therefore zero. This excludes nonzero outputs, without excluding isotropic or projective spaces.
5. **An alternating tensor in dimension at most two.** If (q\leq2) and the unit belongs to (H), isotropy for (B_1) gives (T(f,f,g)=f\cdot g=0), including (f=g). The symmetric cubic tensor restricts to an alternating trilinear form on the logical space. Such a form vanishes in dimension at most two. Again this excludes nonzero outputs only.

The tests preserve degenerate logical spaces with nonzero intrinsic output. They do not require the radical-free assumption that fails in this distance-two setting.

## Certificate and census semantics

The certificate schema is `d2-logical-exclusion-certificates-v1`. Every task index appears exactly once, either in `excluded_tasks` or `survivor_task_indices`. An excluded entry has all applicable proof types and a distinct claim:

| Claim | Tasks |
|---|---:|
| No projective protocol | 4,932 |
| No isotropic subspace | 197 |
| Zero output for every isotropic subspace | 19 |
| Surviving tasks | 760 |

These certificates contain no invented isotropic or orbit census. In particular, a fibre-capacity failure can coexist with many isotropic subspaces. A merger should accept a verified exclusion as a separate kind of coverage evidence, preserving the certificate digest and proof type. It must not create a synthetic native receipt saying `weighted_subspaces=0` for the no-projective or zero-output claims. Only the rank-bound claim actually establishes an empty isotropic domain.

For implementation, retain the original manifest and select its existing task indices from `survivor_task_indices`. Verify the certificate and source hashes before accepting exclusions. This also avoids renumbering historical task receipts.

## Work distribution

| Length (n) | Check spaces | Original tasks | Excluded tasks | Remaining tasks | Check spaces with remaining tasks |
|---:|---:|---:|---:|---:|---:|
| 21 | 4 | 24 | 13 | 11 | 4 |
| 22 | 164 | 1,166 | 970 | 196 | 38 |
| 23 | 14 | 92 | 55 | 37 | 11 |
| 24 | 610 | 4,626 | 4,110 | 516 | 92 |
| Total | 792 | 5,908 | 5,148 | 760 | 145 |

The unavoidable-collision test alone removes 4,767 tasks across 647 check spaces. Other overlapping counts are 1,092 fibre-capacity failures, 197 rank-bound failures, 723 even-line tests and 162 alternating-small-tensor tests. These counts overlap and should not be added.

Remaining tasks by actual logical dimension, including possible radical dimensions:

| (n\backslash q) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 21 | 0 | 2 | 4 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| 22 | 3 | 8 | 28 | 31 | 32 | 32 | 31 | 22 | 8 | 1 | 0 |
| 23 | 1 | 5 | 10 | 11 | 8 | 2 | 0 | 0 | 0 | 0 | 0 |
| 24 | 0 | 23 | 73 | 87 | 74 | 73 | 72 | 64 | 38 | 11 | 1 |

The 48 remaining odd-length tasks have quotient dimension at most nine and provide a useful quick completion tranche. The larger even-length domains contain the expensive tasks. There are 512 surviving tasks with (q\leq6), 189 with (q=7,8), and 59 with (q\geq9). This is a scheduling division, not a logical-dimension truncation.

For priority diagnostics, the all-one check at (n=22) gives quotient dimension 20, with surviving task indices 28–33 for (q=5,\ldots,10). The all-one check at (n=24) gives quotient dimension 22, with indices 1286–1292 for (q=5,\ldots,11). At (n=24), the rank-two unit-containing checks also have dimension 20, with surviving task intervals 1396–1402, 1406–1412 and 1416–1422. These should be monitored separately from the small-quotient work.

## Memory and cluster efficiency

The orbit enumerator stores whole canonical levels and their automorphism generators. Their memory cannot be bounded usefully by (q) alone. At the first vector-orbit level, quotient dimension (d=22) uses a (2^{22})-bit visited array, about 0.5 MiB, and a vector queue whose raw elements can approach 32 MiB. Subsequent canonical levels and generated graphs can be much larger. The existing implementation repeats levels zero through (q) for every separate task with the same (H).

The marked-code graph itself is moderate through length 24: at full row rank (N\leq12), it has at most (n+2^{12}=4,120) vertices and at most (n2^{11}=49,152) incidence edges. The potentially large object is the output tensor graph, whose size uses intrinsic output dimension, not necessarily the task's (q):

| Intrinsic dimension | Vertices | Edges |
|---:|---:|---:|
| 7 | 8,383 | 32,385 |
| 8 | 33,151 | 130,305 |
| 9 | 131,839 | 522,753 |
| 10 | 525,823 | 2,094,081 |
| 11 | 2,100,223 | 8,382,465 |

The existing independent q11 graph benchmark in `verification/tensor-graph-q11.json` measured 1,962,934,272 bytes peak RSS, approximately 1.83 GiB, for its specific tensor test. This is evidence for allocating several GiB per active q11 process, not an upper bound for all logical tasks. Bliss search, retained orbit levels and Python width search add workload-dependent memory. A node should not run one such process per CPU without a memory budget.

Use the many (d\leq17) and (q\leq8) tasks for broad CPU occupancy. Start the (d\geq18) or (q\geq9) tasks with lower concurrency and record per-process maximum RSS; then set concurrency from measured headroom. Isolate the single q11 task initially. Timed-out native orbit tasks currently restart their entire enumeration, so shorter completed tasks should not sit behind repeated expensive restarts.

An exact future efficiency improvement is to enumerate a check space's canonical logical levels once, emitting the required candidates or census at each level. Current separate-q tasks repeat the same prefixes. This would require a new native snapshot and explicit checkpoint identities, but no change in the mathematical search domain.

## Further exact pruning inside a future candidate-only enumerator

At a partial logical space of dimension (i\leq q), bucket coordinates by their current complete columns ((H,U_i)). If a bucket has more than (2^{q-i}) positions, no remaining (q-i) logical bits can split it into distinct final columns. This property is invariant under source automorphisms and holds for every ancestor of any projective final space, so it is compatible with canonical augmentation.

A stronger partial test uses the common orthogonal space of (U_i) for every (B_h). Future rows must lie there. If two currently unresolved positions have equal evaluation on that entire space, their collision can never be resolved. Because they already agree on (U_i), the comparison is well-defined on the extension quotient. Computing the evaluation patterns for each unresolved bucket gives a direct linear-algebra certificate of a dead branch.

At the final level, reject nonprojective complete columns before expensive graph canonicalization. All three improvements require explicitly changing enumeration semantics to projective-candidate enumeration, or separately maintaining an exact full census. They must not silently reinterpret omitted isotropic branches as absent. The frozen worker intentionally computes the full isotropic orbit census and is not changed by this proposal.
