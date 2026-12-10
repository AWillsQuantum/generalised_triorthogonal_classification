# Strict shortening of degenerate nonalternating rank-two protocols

This statement concerns full-support, projective generalised triorthogonal
protocols of exact distance two, with check space H of rank two. Let k be
the physical logical dimension and q the intrinsic output dimension. Suppose
the output is nonalternating and k>q. Then a protocol with the same output
exists at n'≤n−2, with N'=q+2 and w'≤q+2≤k+1≤w. It strictly dominates the
original protocol under the fixed-distance objectives (n,N,w).

Nonalternation forces all three nonzero H-syndrome fibres to be present:
with only two fibres, H contains the unit, which forces the logical bilinear
form B(x,y)=T(x,x,y) to vanish. All physical logical rows are even because
the unit is h1+h2+h1h2 and the mixed moments vanish.

Choose a nonzero logical radical vector z, independent modulo H. The space
of vectors constant on each of the three syndrome fibres is span(H,unit).
Every vector in this space outside H is unit+h for some h∈H, and contraction
with it on two logical rows is B. Since B is nonzero, z cannot belong to
this space. Thus there are positions i,j in one H-syndrome fibre with
z_i≠z_j.

Select q physical logical representatives of an intrinsic quotient basis.
For each representative whose bits at i,j differ, add z. Radical contraction
vanishes, so this changes none of its tensor coefficients; all rows remain
in the original admissible space. The selected rows together with H now
have equal full columns at i,j. Delete this pair and cancel all further
pairs of equal full columns. Every deletion preserves all mixed moments and
all output tensor coefficients over F2; at least one pair was deleted.

The remaining H retains rank two. If its rank dropped to one, full support
would make its only nonzero row the unit and force an alternating output,
contradicting preservation of the nonalternating tensor. Intrinsic
nondegeneracy preserves the q logical directions modulo H, so the new full
rank is q+2. Columns are nonzero and distinct by construction. Since q≥2,
n'≥q+2≥4 exceeds the three nonzero check labels. Two surviving columns
therefore share their H syndrome and differ logically: the new distance is
exactly two.

Finally, N'=q+2 gives the trivial upper bound w'≤q+2. The established
inclusive-prefix/inclusive-suffix convention gives w≥k+1 for the original
protocol, and k>q gives q+2≤k+1. Both input length and full footprint strictly
decrease; compressed footprint does not increase.

This is a Pareto-dominance theorem, not an empty physical-census claim.
The current length-30 raw and normalized censuses retain their degenerate
flags. As a consistency control, all nine degenerate minimum-k rows of
the independently audited provisional rank-two table already have explicitly
verified dominating earlier costs. The theorem was separately reviewed by
the mathematical agent; no production exclusion mask has been changed.
