# Independent audit of logical-task exclusions

All five criteria in `analysis/propose_logical_pruning.py` are necessary conditions for a projective protocol with nonzero output. They safely reduce the frozen lengths-21-through-24 manifest from 5,908 tasks to 760 tasks requiring logical enumeration. They do not change the check-space domain or the required range of logical dimensions.

Write H for the check space, E=span{h_i,h_i*h_j} for the linear and pair-product constraints, V=E-perp, and Q=V/H of dimension d. Every logical row lies in V. Check triorthogonality gives H contained in V. These facts are independently verified for the certificate bases.

1. **Unavoidable complete-column collision.** If two positions i,j have the same check syndrome and e_i+e_j belongs to E, every f in V obeys f_i=f_j. Their logical labels and check syndromes therefore coincide for every choice of logical subspace. No projective matrix exists. The certificate explicitly expresses e_i+e_j as a combination of the rows defining E.

2. **Fibre capacity.** A fibre of m positions with the same check syndrome requires m distinct logical labels. A k-dimensional logical space has only 2^k labels. Thus m>2^k excludes projectivity. The certificate lists the whole fibre and checks its syndrome.

3. **Alternating-form rank.** For h in H define B_h(f,g)=sum_j h_j f_j g_j. It is alternating on V because B_h(f,f)=h dot f=0. It descends to Q because every h*h' belongs to E. If its rank on Q is 2t, every totally isotropic subspace has dimension at most d-t: its image in the nondegenerate quotient has dimension at most t and its intersection with the radical has dimension at most d-2t. A k>d-t task therefore has no isotropic subspace. One check combination and its rank suffice as a certificate. Both implementations additionally maximize over every h in H. Rank zero includes the elementary k>d exclusion.

4. **An even logical line.** If the all-one word belongs to E, every f in V has even weight. On a one-dimensional logical space the only tensor coefficient is T(f,f,f)=weight(f) modulo two. It vanishes. There can be isotropic and projective spaces, but their intrinsic output is Clifford-only.

5. **A small alternating output.** If the all-one word belongs to H, common isotropy includes B_1(f,g)=f dot g=0. Every repeated-index tensor coefficient consequently vanishes. The tensor is an alternating trilinear form, and such a form vanishes on dimensions one and two. Every isotropic logical space of those dimensions has zero intrinsic output.

The distinction between these conclusions is essential. Criterion 3 proves a zero isotropic census. Criteria 1 and 2 prove a zero projective census. Criteria 4 and 5 prove only zero qualifying non-Clifford outputs. The production certificates state these different claims and do not fabricate a weighted isotropic census. The independently enumerated n=16,r=3,k=2 test has 7,275 isotropic logical spaces, including 864 projective spaces, all with zero output. The n=8,r=1,k=2 capacity exclusion has 315 isotropic spaces.

`independent_filters.py` imports no production pruning code. It reconstructs E, V/H, all physical bilinear forms and all fibre sizes, then independently applies the five mathematical tests. It reproduces exactly the same survivor set and every reason on all 5,908 tasks. Overlapping exclusion counts are 4,767 for collisions, 1,092 for capacity, 197 for rank, 723 for even lines and 162 for small alternating outputs.

`regression.py` checks every one of the 103 completed censuses through length 16 and all 505 completed logical-task receipts at lengths 18 and 20. All 425 tasks that would be excluded have zero qualifying candidates. The stronger projectivity and isotropic-census claims also match their recorded values. Thirteen fresh exhaustive RREF enumerations provide independent raw counts, including positive CCZ, controlled-S and two-T controls, collision exclusions and the nonempty zero-output example above. Every raw count matches the completed native orbit census.

The production generator and verifier were also read independently. Their coefficient witnesses, quotient completeness checks, rank calculations and manifest consistency checks implement the proofs above. `regression.json` binds the checked files and frozen certificate hashes. These filters provide proof receipts for excluded tasks; the 760 surviving tasks still require the complete isotropic-orbit enumeration and subsequent exact Pareto analysis.
