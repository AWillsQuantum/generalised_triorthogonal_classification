# Maximum physical dimension for arbitrary full-support checks

Let H be any full-support binary check space of rank r, R contain H, and assume
the mixed triorthogonality condition h dot (a*b)=0 for all h in H and a,b in R.
Suppose n is even and dim R=n/2. The distinct nonzero column syndromes partition
the coordinates into blocks. Then R is exactly a direct sum of binary self-dual
codes on those blocks. In particular, every syndrome multiplicity is even.
Conversely, every such direct sum is a valid R containing H.

Here is a proof that does not assume the unit vector belongs to H. Extend scalars
to K=GF(2^r), choose an F_2-independent basis lambda_1,...,lambda_r of K, and let
g=sum lambda_i h_i. Full support makes every coordinate g_j nonzero. Mixed
triorthogonality gives g R_K contained in R_K^perp, hence equality by dimension.
For every h_i, multiplication by the diagonal vector h_i/g therefore preserves
R_K. These commuting diagonal operators have distinct simultaneous eigenvalue
tuples on distinct syndrome types: s_i/g(s)=t_i/g(t) for all i implies s=t,
because nonzero binary vectors can only be proportional over K when equal.

Polynomial interpolation in these operators produces every syndrome-block
projector. Explicitly, for each other syndrome t choose a coordinate i with
different eigenvalues, and multiply the normalized factors which equal one on
s and zero on t. Thus R_K decomposes blockwise. Each resulting block projector
has binary entries, so it preserves R_K intersect F_2^n = R. This descends the
decomposition to the original binary space. On a block choose h_i equal to one
there: the mixed condition makes its R block self-orthogonal. Its dimension is
at most half its block length, and equality of the total dimensions forces
equality in every block. Each block code is self-dual and contains its unit
vector, proving the converse as well.

The exact top-level labeled mass is the product, over syndrome blocks of length
2a, of product_(j=1)^(a-1)(2^j+1). Coordinate orbits are tuples of self-dual code
classes modulo the subgroup of GL(r,2) which permutes the syndrome types while
preserving their multiplicities. The complete check automorphism group also
contains independent coordinate permutations inside each block. Arbitrary
equal-size block swaps need not preserve H when the syndrome types are linearly
dependent, so one must use this actual syndrome-automorphism subgroup.

Every such maximum-N protocol has compressed width w=k+1 (physical k=N-r).
Order columns blockwise. During the current block, the prefix R rank is at most
N minus the sum of all future block dimensions. The suffix H rank is at most
one plus the number of future blocks. Each future block dimension is at least
one, giving inclusive-cut width at most N-r+1=k+1. At the final column, full
prefix rank N and nonzero suffix syndrome give the matching lower bound.

This theorem classifies the full maximum-N stratum. For dependent syndrome
types it does not show that every smaller R extends to that stratum. Such an
extension theorem holds for the independent-syndrome family in PROOF.md, but
fails in general. For example, take three blocks of length four, checks A+C and
B+C, and two logical rows which restrict to 1100 and 1010 in each block. Their
three block pairings are all one, so the check constraints hold; each block is
projective, the physical matrix has rank four, and d_Z=2. Every maximum-N parent
has zero pairing separately on each block, so none can contain this R.

## Three syndrome types at check rank two

Write Q_i=even(block_i)/<unit_i>, dim Q_i=2m_i, and J for the span of the three
block units. The check constraints force the three alternating forms induced
on W=image(R) in direct sum Q_i to coincide. Let their common rank be 2t.
Choose a nondegenerate summand S of W of dimension 2t. Its projection into each
Q_i is injective and symplectic. The radical Z of W projects isotropically into
the corresponding symplectic complements, so

    dim Z <= sum_i (m_i-t),
    dim W = 2t + dim Z <= sum_i m_i-t,
    dim R <= dim J + dim W <= n/2-t,
    k <= n/2-2-t.

At N=n/2, equality forces t=0 and J contained in R, recovering precisely the
direct sums above. This bound also explains the omitted nonzero-rank lower
branches in any descent beginning only at maximum N.
