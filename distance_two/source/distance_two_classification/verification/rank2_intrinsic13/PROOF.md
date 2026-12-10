# Nonalternating intrinsic dimension 13 through input length 33

The scope is exact distance two, nonzero outputs modulo CNOT and S, intrinsic
tensor dimension 13, and input length at most 33. All physical witnesses are
projective and have full-support check space. This is a sector result, not a
claim that every logical task at those lengths has been enumerated.

## Exhaustive physical scope

Write r for check rank, k for physical logical dimension and N=r+k. The reviewed
full-support bound gives N <= floor(n/2), and intrinsic dimension q <= k. A
rank-one full-support check is the unit and forces an alternating tensor, so
nonalternating outputs require r>=2. At n<=29 this cannot accommodate q=13.
At n=30 the only possibility is N=15, which is saturated; the independently
proved maximum-N theorem decomposes R into self-dual syndrome blocks and makes
the output alternating.

At either odd length 31 or 33, the dimension bound leaves r<=3. Every nonzero
syndrome indicator on F_2^r is a polynomial of degree at most three with zero
constant term. The check moment identities therefore force every nonzero
syndrome multiplicity to be even. Full support then forces even total length,
a contradiction. Additional zero coordinates, which are Pareto removable, are
excluded by the full-support protocol normalization.

At length 32, r>=4 is impossible. The alternatives (r,k)=(3,13) or (2,14)
are saturated N=16 and alternating, including outputs with logical radicals.
Only r=2, k=13, N=15 remains. If the check contains the unit, alternation again
follows. Otherwise all three nonzero check syndromes occur in even blocks.
On the even/unit quotient of each block the mixed identities require the
three pulled-back symplectic forms to equal one form B of rank 2t. The reviewed
common-rank inequality is k <= n/2-2-t = 14-t. Nonalternation means t>0,
so k=13 forces t=1 and equality. These are precisely the maximal t1 glued
spaces, formed from all block self-orthogonal D containing the block unit,
of codimension one in a self-dual code, with minimum weight at least four.

Every such D extends to a binary self-dual code. The complete self-dual
catalogues, exact labeled masses, complete hyperplane descent and fixed-H
gluing masses certify the block and maximal seed domains. The independently
checked n24 extension is necessary for the largest block. The complete rank2
domain has 24 H: five unit-containing two-block types and nineteen three-block
types. Five three-block types have a size-two fibre and cannot be projective;
another five have an empty t1 block catalogue. Nine positive types yield 603
distinct marked physical flags, each independently full-word canonicalized.
Their intrinsic dimensions are 541 at 13, 56 at 12 and 6 at 11. The latter
62 flags remain in the physical audit and are outside this output sector.

## Exact output equivalence

The existing, checked cap2048 tensor normalizer is unchanged. It gives 366
distinct bounded canonical tensors from 510 physical flags and an explicit
invertible basis for each. A Linux build independently reproduces every key
and decision; all bases are replayed against the original physical columns.
The bounded predicate is GL invariant, so its outputs cannot equal any of the
31 unsupported flags.

For these 31 flags, the diagonal bilinear form has rank two and all linear
moments vanish. The unique characteristic vector z satisfying
T(z,x,y)=B(x,y) is GL covariant: existence is checked, uniqueness follows from
the tensor having zero radical. Initial nonzero-vector colors are contraction
rank, whether T(v,v,-) vanishes, and whether v=z. Every subsequent XOR
convolution counts pairs of whole invariant classes with sum v, so its ordered
integer signature is invariant. The general kernel refinement records, for
all x in ker(T(v,-,-)), the joint histogram of (color(x),color(x+v)). Both
vectors and the entire kernel transform covariantly. It does not require
v itself to lie in the kernel. Zero has its own color. The preceding color
is included, so classes never merge and stopping at unchanged class count
is invariant. The complete ordered history of class signatures and sizes is
therefore a GL invariant.

The 31 tensors have exactly fourteen different histories. Different histories
prove inequivalence. For each history, explicit invertible source and target
bases give identical full tensor coefficients; seventeen maps cover all
nonrepresentative flags. These are replayed independently using physical
coordinate-intersection parities. Thus each history is exactly one class
within this finite exhaustive sector. Descriptor equality alone is never
used as a general isomorphism test. Bounded backtracking failures carry no
inequivalence claim. Fresh dense GL changes of all31 tensors preserve the
descriptors and yield independently replayed positive maps.

The fourteen new labels are explicitly finite-sector identities through33.
They must not be compared to arbitrary future tensors using descriptor
equality alone. Future aliases require explicit basis equivalence or another
complete finite separation proof. Existing NQ13 bounded IDs remain unchanged;
alternating dimension13 outputs are disjoint by the GL-invariant diagonal
bilinear form. No prior nonalternating dimension13 class exists below32.

## Pareto costs and schedules

All 380 output classes first occur at n=32 with physical k=13 and r=2, hence
N=15. The final-column inclusive width bound gives w>=k+1=14. Each maximal
glued seed contains a nonzero word supported entirely in one syndrome fibre.
Ordering that fibre last proves w<=14 by the independently reviewed exact
rank2 width theorem. Every explicit order is checked using the prefix/suffix
rank formula. Thus all380 costs (32,15,14) are Pareto optimal in the stated
sector through33; choosing one physical witness per class loses no cost point.
This argument holds distance fixed at exactly two and does not compare to
distance-three protocols.
