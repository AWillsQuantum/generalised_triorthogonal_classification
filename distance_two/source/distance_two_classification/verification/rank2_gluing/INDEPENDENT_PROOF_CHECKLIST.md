# Rank-two, three-fibre maximal parents at fixed common bilinear rank

Scope: fix a full-support rank-two check space H with all three nonzero binary syndrome types. Let their even lengths be m1,m2,m3, total n. This is a mathematical completeness argument and implementation checklist, not an enumerated census or a Pareto exclusion.

Write J for the span of the three disjoint block units. Products of check rows span J, so every allowed physical row is even on each block. The even space on block i modulo its unit is a nondegenerate symplectic space Wi of dimension mi-2. The two check forms force all three block bilinear forms pulled back to R to agree, say with common rank 2t. In particular t <= min_i(mi/2-1).

Choose a 2t-dimensional symplectic complement S to the common radical. Its projection Si into each Wi is injective and symplectic. The projection of the radical is isotropic in Si-perp. Extend each such projection to a Lagrangian Li of Si-perp. Adjoining all block units and allowing the three Li independently, while retaining the common S identification, gives a physical extension Rmax containing R. On block i its projection Ci has dimension mi/2+t, and its radical Di=Ci-perp has dimension mi/2-t. Each Di is self-orthogonal, contains its block unit, and Ci=Di-perp. The global dimension is

    dim Rmax = 2t + sum_i dim Di = n/2 - t.

The common form on Rmax still has rank 2t. Thus every protocol with this common rank has a maximal parent of this form. If R was projective, Rmax remains projective. A maximal parent is projective exactly when each Ci has distinct columns: columns in different syndrome fibres are already distinguished by H. Within a fibre, equality of columns of Ci is equivalent to a weight-two vector in Di. Since Di is even, the criterion is minimum nonzero weight at least four.

Every self-orthogonal Di containing the unit extends to a binary self-dual code of length mi. Therefore a complete self-dual catalogue, followed by all codimension-t subcodes containing the unit and independent duplicate removal, covers all required Di. Do not restrict to self-dual parents of minimum distance four: a suitable Di of distance four may extend to a self-dual parent having weight-two words. Filter the resulting Di, not the starting catalogue, unless a separate extension theorem proves this restriction harmless.

## Exact equivalence action

For a fixed ordered triple of canonical block codes Di, choose symplectic bases of Qi=Di-perp/Di. A glued maximal parent is specified by two symplectic isomorphisms f2:Q1->Q2 and f3:Q1->Q3. The diagonal image in Q1+Q2+Q3 is the graph of (f2,f3); adjoining D1+D2+D3 gives the physical parent. All pairs in Sp(2t,2)^2 must be covered.

Let Ki be the exact image of Aut(Di) in Sp(Qi). For coordinate permutations preserving the ordered block-code triple, the action is

    (f2,f3) -> (g2 f2 g1^-1, g3 f3 g1^-1), gi in Ki.

Thus one needs the orbits of K2 x K3 on the left and the diagonal K1 action on the right. Quotienting the two isomorphisms independently by unrelated right actions is generally incorrect: the same g1 acts on both. For t=1, Sp(2,2)=GL(2,2)=S3 and the entire pair universe has only 36 elements, so direct exhaustive orbit closure is preferable.

Additionally include all check-syndrome permutations realized by GL(2,2) and compatible with fibre lengths and block-code equivalence. All six permutations of the three nonzero syndrome types occur in GL(2,2); after selecting a canonical ordered block-code tuple, its stabilizer only swaps isomorphic codes of equal length. These swaps change the chosen reference block and act nontrivially on (f2,f3). Derive this action from physical block swaps and re-extract quotient maps, or canonicalize the resulting full marked flag. Do not merely sort the two matrices.

## Required independent checks

- Bind the complete block catalogues and their prior mass certificates. Check every Di for rank, unit membership, self-orthogonality, and absence of weight two. Check codimension-t descent includes all parents and retains the unit.
- Compute Aut(Di) with a faithful code graph, not an invariant subset lacking a spanning proof. Derive its quotient action from actual coordinate permutations and verify every image preserves the symplectic form. Use full generated-group closure, not only individual generator orders.
- Verify the chosen quotient bases span Ci/Di; quotient dimension is exactly 2t. For each glued parent, check full rank, H containment, all mixed triple conditions, the common rank, and projectivity independently from physical rows.
- Cross-check gluing-orbit representatives with a separate full marked-code canonicalizer. In small controls compare complete marked keys, exact automorphism orders, orbit weights, projective/nonzero counts, and actual candidate matrices after recanonicalization, not only output tensor counts.
- Distinguish the stabilizer of a fixed H from the full symmetric group. For fixed H the coordinate group has order (product mi!) times the number of permutations of equal-sized syndrome fibres. Use |Aut(H)|/|Aut(H,R)| for labelled extensions of fixed H; do not silently use n!/|Aut(H,R)|.
- Downward traversal must retain all admissible projective descendants, including zero-output intermediates needed for a census. Common rank may fall on a subspace: fixed-rank parent coverage is a complete discovery union, but descendants from different t strata can overlap. Deduplicate full marked flags before claiming counts or weights.
- Ordinary symplectic extension-count formulae for the unit-check case do not automatically apply here. A complete maximal-parent seed plus exact gap-free downward traversal can certify coverage without inventing a common constant extension multiplicity. Any rank-specific mass recurrence needs an independent derivation.
- Resource limits, incomplete gluing or descent, and empty partial files must fail closed. A bounded pilot has no full-domain coverage claim.

Independent proof review: d2_math, 2026-12-09. No frozen production files were changed.
