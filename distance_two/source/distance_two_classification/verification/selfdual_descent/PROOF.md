# Independent syndrome blocks and self-dual descent

This note concerns full-support check spaces H whose distinct nonzero column
syndromes are exactly r linearly independent vectors, where r = dim H. Changing
the basis of H makes its rows the indicators of disjoint coordinate blocks of
lengths n_1,...,n_r. Triorthogonality forces every n_i to be even. This special
case does not cover arbitrary check spaces with dependent syndrome types.

Write E_i for the even-weight vectors in block i, u_i for its unit vector, and
Q_i = E_i / <u_i>. The ordinary dot product induces a nondegenerate alternating
form on Q_i, of dimension 2m_i = n_i-2. The logical quotient is
Q = direct sum Q_i. A subspace U = R/H is admissible precisely when every block
projection pi_i(U) is isotropic in Q_i. The row conditions with a check vector
are exactly these dot products; products of distinct block checks vanish.

## Maximal spaces and coordinate equivalence

Each pi_i(U) extends to a Lagrangian L_i in Q_i. Its inverse image D_i in E_i
is a binary self-dual code of length n_i. Conversely every binary self-dual code
contains its unit vector, since every codeword has even weight. Thus every R is
contained in direct sum D_i. The maximum dimensions are

    dim R = n/2,       dim U = q_max = n/2-r = sum_i m_i.

At this dimension U equals the direct sum of its Lagrangian projections, so the
top spaces are precisely these direct sums. This proves descent completeness:
enumerate all top spaces and all codimension-one subspaces containing H,
canonicalizing the marked pair (H,R), until the desired dimension is reached.
Do not remove zero-output intermediate spaces: their descendants may have
nonzero output tensors.

The permutation group preserving H is

    Aut(H) = (product_i S_(n_i)) semidirect (product_s S_(b_s)),

where b_s counts blocks of size s. Indeed, the inclusion-minimal nonempty
supports in H are exactly its blocks; a coordinate permutation must permute
these atoms, preserving their sizes. Top orbits are therefore multisets of
self-dual-code equivalence classes separately for each block size. If a_s is
the number of length-s binary self-dual classes, their number is
product_s binomial(a_s+b_s-1,b_s). For a representative tuple, its stabilizer
order is product_i |Aut(D_i)| times product_(s,C) multiplicity(s,C)!.
Equivalences between isomorphic blocks provide the swaps in the latter factor.

For projective candidates only, one may omit top tuples containing a weight-two
word in any block. In a self-dual code D_i, equality of columns a,b is equivalent
to e_a+e_b belonging to D_i. Every subspace of such a code inherits that column
equality. Conversely, if R is projective, its projection on each block already
separates that block's columns; any self-dual extension still separates them.
This restricted descent is complete for projective candidates, but its retained
orbit counts are not the full isotropic census below. The full census includes
the omitted spaces and also the zero-output spaces.

## Exact labeled census in every dimension

Let [a b]_2 be the Gaussian binomial coefficient, zero outside 0 <= b <= a.
The number of d-dimensional isotropic subspaces in a 2m-dimensional symplectic
space is

    I(m,d) = [m d]_2 product_(j=m-d+1)^m (2^j+1).

Fix projection dimensions d_i. After selecting the projected isotropic spaces,
let A_q(d_1,...,d_r) count q-subspaces of direct sum F_2^(d_i) that project onto
every factor. Define S(t,d) = product_(j=0)^(d-1)(2^t-2^j), with S(t,d)=0
for d>t. Counting surjective component maps from F_2^q, and using subspace-lattice
Mobius inversion on their common kernel, gives

    A_q(d) = (1/|GL(q,2)|) sum_(s=0)^q
             [q s]_2 (-1)^s 2^(s(s-1)/2) product_i S(q-s,d_i).

The division removes the choices of basis of the resulting embedded q-space.
An independent inversion over proper codomain subspaces gives

    A_q(d) = sum_(0<=e_i<=d_i)
             (product_i [d_i e_i]_2 (-1)^(d_i-e_i)
                          2^((d_i-e_i)(d_i-e_i-1)/2)) [sum_i e_i q]_2.

Consequently the complete labeled count is

    F(q;m_1,...,m_r) = sum_(0<=d_i<=min(m_i,q))
                       A_q(d) product_i I(m_i,d_i).

At q_max only d_i=m_i contributes, and A=1, recovering the product of the
binary self-dual labeled masses. For a complete marked-orbit enumeration,
sum |Aut(H)|/|Aut(H,R)| must equal F. This is an independent necessary check;
coverage and exact orbit canonicalization remain part of the completeness
proof. `audit.py` imports no production implementation, compares both inversions,
and exhaustively checks all ordinary binary subspaces for small quotients.

## Exact compressed width for this special family

Every such physical protocol has w = k+1, where k=dim(R/H), including protocols
whose output tensor has a radical. Use the standard inclusive-cut width formula

    width(cut) = rank(R on prefix) + rank(H on suffix) - r.

Order columns block by block. During block i, the prefix restriction of H has
rank i, and the inclusive suffix restriction has rank r-i+1. Since R/H has
dimension k, rank(R on prefix) <= k+i. Every cut therefore has width <= k+1.
At the final column the full prefix has rank k+r and the nonzero last syndrome
gives suffix rank one, so every order has width >= k+1. The block order is an
explicit optimal ordering; an executable schedule still needs the ordinary
schedule constructor and independent replay. The cost uses physical k, not the
intrinsic dimension after quotienting the output radical.
