# Length 30/31 correctness and type bounds

For full-support check space H, the common-isotropic physical row space
R contains H. Over the rational function field F2(t_1,...,t_r), the diagonal
form with diagonal entry sum_i t_i h_ij is nonsingular: full support makes
each diagonal polynomial nonzero. Generalised triorthogonality makes R
totally isotropic for this form. Hence R is contained in its orthogonal
complement and N=dim R<=floor(n/2). This argument includes degenerate output
tensors and does not use distance at least three.

At n<=31, N<=15 and k<=14 because H has positive rank. The complete supplied
n30 domain has 131,602 check spaces and 1,164,309 logical tasks, with r=1..10,
k<=14 and N<=15. Its q14 task has rank-one H, necessarily the unit check.
The supplied n31 domain has 2,377 check spaces and 22,113 tasks, with r=4..8,
k<=11 and N<=15. The odd-length lower bound r>=4 is also structural: when
r<=3, positive-degree monomials of degree at most three span every function
on the nonzero syndromes. Vanishing triorthogonal moments therefore forces
every nonzero syndrome multiplicity even, contradicting odd full-support n.

The quotient V/H has dimension at most n-2r, because V is contained in H
perp and contains H. It is therefore at most 28 for n30 and at most 23 for
the actual n31 domain; the supplied n31 certificate has an even tighter
maximum. The explicit extension-vector orbit routine requires dimension
below 31, and the doubled quotient coordinates remain below 64. Physical
masks occupy at most 31 bits; packed logical-plus-check columns at most 15.
The marked code graph requires total rank below 24, satisfied by N<=15;
its largest full codeword list has 2^15 entries. The hyperplane invariant
requires logical dimension below 20, satisfied by k<=14. Pair error counts
are at most binomial(31,2)=465. Group orders and weighted orbit sums continue
to use GMP exact integers; the unchanged native routines do not convert
these quantities back to fixed-width arithmetic.

The new raw source changes no extension set, stabilizer action, parent
criterion, orbit key, exact orbit weight, projectivity test, or tensor-radical
treatment. It expands the CLI caps, validates physical masks and the proved
N bound, and uses size_t when iterating the returned representative vector.
The marked-layer implementation is copied byte-for-byte from n29. Thus no
new mathematical exclusion enters the length-30/31 search.

The q14 tensor has 469 independent parity coefficients, stored in eight
64-bit words with 21 valid bits in the last word. Legacy dispatch is retained
for intrinsic dimension at most 13, including when physical k=14 has a
radical. At intrinsic 14 the new fixed-cap exact hybrid is deliberately a
new canonicalization scheme. The small-graph proof and invariant branch
decision were independently reviewed before copying the implementation.
With at most 128 selected primal vertices, its pair and dual sets have at
most 8,256 entries each; graph indices are far below the unsigned limit.
The full q14 fallback has 44,780,201 vertices and 313,166,506 edges. Its
Bliss certificate length is dynamically guarded before every relevant
narrowing/index recomputation; overflow is an explicit failure, never a
published key. The completed cluster pilot verified both real fixture bases
within the guard and memory allocation.

These arguments establish admissible search scope and exact output
equivalence. Resource exhaustion or an unfinished task still prevents a
classification-completeness claim. The local tests are implementation
regressions and selected new-length witnesses, not enumeration of the entire
length-30 or length-31 domain.
