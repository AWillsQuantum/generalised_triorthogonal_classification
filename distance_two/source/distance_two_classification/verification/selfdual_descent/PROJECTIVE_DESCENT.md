# Projective-only unit-check descent

Fix the unit check H at even input length n. Let an upper isotropic quotient U
have dimension k+1, with physical logical-column labels c_j in F_2^(k+1).
A child is the kernel of a nonzero functional f. Two child columns agree iff
c_i+c_j annihilates ker f. If the parent is projective, c_i+c_j is nonzero, so
this happens exactly when f=c_i+c_j. The forbidden hyperplanes are therefore
the set of distinct coordinate differences, with multiplicity removed.

If a parent is nonprojective, its equal columns remain equal in every child.
Conversely every extension of a projective child remains projective. Thus
starting from the complete projective top stratum and discarding only
nonprojective children preserves the complete projective orbit set in every
lower dimension. Zero-output projective spaces must remain in the ledger.

For a fixed isotropic child U of dimension k, upper extensions correspond to
one-dimensional subspaces of U-perp/U. This is a symplectic space of dimension
n-2-2k, and over F_2 it has exactly E=2^(n-2-2k)-1 such lines. For every complete
projective upper orbit list, the exact labeled projective child mass is

    (sum_upper |S_n|/|Aut(H,R_upper)| * admissible_hyperplane_count) / E.

The numerator counts labeled incidences, not orbits of hyperplanes under the
parent automorphism group. The latter may be used for generating child
representatives, but not substituted as the incidence multiplier. Require
0<=k<=n/2-2 when applying this recursion; E is zero at the top dimension.

Any resulting receipt must distinguish the full projective census from the
full isotropic census. Its all-isotropic orbit count is unknown unless supplied
by a separate complete enumeration; projective weighted mass is not a valid
replacement for the symplectic total. Explicit genuine child flags, exact
canonical orbit uniqueness and exact automorphism orders, combined with the
recursively certified mass, establish completeness of the projective list.

`audit_projective_incidence.py` enumerates every hyperplane of every small
self-dual parent at n8,10,12,14,16, checks the forbidden-functional criterion
directly on physical matrices, and verifies the incidence formula using the
independent original full-word canonical graph.
