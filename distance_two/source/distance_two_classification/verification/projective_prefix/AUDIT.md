# Independent unit-check hereditary-pruning audit

The isolated prototype correctly retains the complete projective protocol
domain for even n8..28 with H=<1>. It does not enumerate the complete isotropic
domain, and its new census schema makes that distinction explicit. No change
to the production adapter or active enumeration is approved by this audit.

Let R be the full physical row space. With the unit check, R is self-orthogonal.
If e_i+e_j belongs to R, every isotropic descendant R' contains R and lies in
R-perp. Hence every row of R' has equal coordinates i,j, and the complete
physical columns coincide. Such a state has no projective descendant.
Conversely, if a child has no weight-two word then none of its ancestors can
contain one. In particular every hyperplane parent of a retained child is
retained. The existing canonical-parent minimum therefore still has an
eligible minimizing parent; no output-based, nondegeneracy, or current-column-
distinctness pruning has been introduced.

For one-step extensions R+<v>, a new weight-two word p occurs exactly when
v+R=p+R. An isotropic extension can contain p only if p lies in R-perp, which
means its two parent columns agree. Thus the implementation's set of reduced
equal-column pairs is exactly the forbidden extension-coset set. That set is
invariant under the parent's coordinate automorphism group. Testing one
representative of each extension-vector orbit therefore removes entire
forbidden orbits and preserves all allowable extensions. Since the retained
property is globally invariant, retained support-group orbit sizes remain
the original exact group-order ratios, with no rescaling.

The CLI explicitly excludes n2, where the unit check itself has weight two,
and restricts the prototype to even n>=8 and a single unit check. The actual
classification's shorter-length impossibility proof is separate. The core
argument could be generalized to full-support H: a weight-two vector in R
forces equal nonzero check syndromes, and a check h taking value one there
makes B_h(e_i+e_j,x)=x_i+x_j. That generalization is not part of the reviewed
prototype scope.

Independent verification in `audit.py` imports no production linear algebra.
It exhausts all n8 self-orthogonal spaces containing the unit, with subspace
counts 1,63,315,135. It checks 11,466 actual isotropic extension transitions,
including 4,746 forbidden-coset comparisons against direct weight-two
membership, and checks the hereditary-parent statement directly. It also
rechecks all frozen file hashes and every stored even-length ledger through
n24. All 1,535 nonzero candidate records agree exactly with the unpruned worker,
and their matrices are independently checked for projectivity and absence of
weight two. Projective/nonzero orbit counts and exact weights agree at every
level. The analytically supplied full weighted counts agree with the separate
symplectic product formula and the unpruned census.

`projective_census` has retained counts, complete projective/nonzero counts, an
explicitly null full isotropic orbit count, and a separately named analytic
full weighted count. Pruned extension attempts can count the same child orbit
from several parents, so they are correctly labeled cumulative attempts rather
than discarded orbit classes. No old `representatives` or `weighted_subspaces`
field is supplied. The existing staged adapter rejects this schema, as its
frozen scope test confirms. Production adoption would require a new reviewed
adapter/receipt contract; renaming retained counts to the old full-census
fields would be incorrect.

Results are in `audit.json`, bound to the frozen experiment manifest
`da9dbe8ba0e69e42d52fc42e26eae58c6481bdd1d548e91814e105db41999d48`.
No mathematical or schema ambiguity remains within the prototype's stated
scope. Its timing advantage is empirical and does not change the exponential
growth of the underlying physical classification.
