# Exact-distance-two classification

The domain follows the released matrix convention. A protocol is a full-row-rank binary matrix G=[G1;G0] with pairwise distinct complete columns. The logical rows are G1 and the check rows are G0. Every overlap of one, two or three rows involving a check row has even parity. A zero complete column is allowed in the unreduced domain. Nonzero intrinsic output tensors are grouped up to CNOT and S equivalence. Within each output class and exact distance two, the costs are input count n, full row count N and optimised live-row width w.

The distance-three frontier, its 67 output-distance sectors and its logical-dimension exclusions are specific to that earlier classification. Distance two requires fresh output discovery and fresh completeness evidence.

## Why the old pointed-support domain needs extension

Write a complete column as (lambda,x), where x is its check syndrome. Distance at least two forces x=0 to imply lambda=0. Exact distance two means that some two columns have the same x and different lambda. In a projective matrix the latter is equivalent to a repeated nonzero check syndrome, once the weight-one condition is imposed.

The earlier support correspondence used distance at least three to prove that check syndromes were distinct. A set of distinct check syndromes, even with its distance parameter changed to two, consequently cannot produce an exact-distance-two protocol.

A zero complete column can be deleted while preserving row rank, overlap equations, output and exact distance. Deletion cannot increase w. Its shorter representative dominates it. Thus a Pareto search may require every check syndrome to be nonzero.

## Parity cores and catalogue reuse

For a check-syndrome multiset X, let P contain precisely the nonzero syndromes having odd multiplicity. Check triorthogonality says that the sums over P of all positive-degree monomials through degree three vanish. Let Y=P when |P| is even and Y=P union {0} when |P| is odd. Then Y has vanishing moments of every degree through three. If P is nonempty, Y is a positive-length projective unital triorthogonal support after expressing its affine span in independent coordinates.

The released unital catalogue therefore supplies the possible nonempty parity cores. Its source length c is |P| or |P|+1, according to parity. The complete protocol length is n=|P|+2t after including all even multiplicity additions, with t nonnegative. All relevant placements of these extra syndrome pairs, including syndromes outside the span of P, must be enumerated up to simultaneous linear equivalence. The empty core is an essential additional source family at every even length. Pointing cases alone do not enumerate these pair additions.

At an even maximum protocol length L<=54, every nonempty parity core required has unital length c<=L. At odd L, a core with |P|=L may require the next even parent length L+1. The existing unital classification thus supports parity cores through protocol length 54, provided the new pair-lift enumeration is complete. The old parent dimension bound applies to the parity core, and cannot be transferred directly to the full repeated-syndrome matrix.

Every nonempty Y has at least 16 points by the Reed-Muller minimum-weight bound. Therefore P is empty for n<15. Every syndrome multiplicity is then even, so all potentially Pareto-optimal protocols below length 15 have even length. They are obtained by duplicating each coordinate of a binary check code of length n/2. The shorter code can itself have repeated columns.

## A distance-two check-code bound

Every nonzero word h in the check space has weight at least eight. Choose h as one coordinate of the full row space and restrict complete columns to h=1. Projectivity gives a set of distinct points in this affine hyperplane. The mixed-overlap equations with h give vanishing moments for the constant, all linear functions and all quadratic functions on the hyperplane. Removing any affine dependencies yields a nonzero word orthogonal to degree-two polynomials. Reed-Muller duality gives minimum nonzero support weight eight.

There is also a general row-count bound N<=floor(n/2). Since the check space has full support, over a sufficiently large finite extension of F2 there is a check word h whose every coordinate is nonzero. One can avoid the finite union of n coordinate hyperplanes. The diagonal weighted form B_h(u,v)=sum_j h_j u_j v_j is nondegenerate. Mixed trilinearity makes the extension of the full row space R totally isotropic for B_h. Thus 2 dim(R)<=n. In particular logical dimension is at most floor(n/2)-r.

Thus there are no protocols with a nonzero magic output and distance at least two below length eight. A zero-dimensional check space would make every nonzero complete column a weight-one logical error. Below length 15, the paired check code has minimum nonzero weight at least four. The binary Griesmer bound implies check dimension r<=3 at n<=14. This gives a small, independently exhaustive starting domain.

At n=8 there is a positive example. Take one all-one check row and three logical rows consisting of the coordinate functions on F2^3. The eight complete columns are distinct, the mixed overlaps are even, and the only nonzero tensor coefficient is the cubic coefficient. The output is CCZ, N=4, and the repeated check syndrome gives exact distance two. The width is four because the unit check remains live at the final rotation, where all three outputs are live. Conversely, the four rows realise width four. This is the unique nonzero intrinsic output at length eight. Every nonzero check word must have weight eight, forcing check dimension one. The even-weight logical space modulo the unit has a nondegenerate alternating pairing and dimension six, so isotropic logical dimension is at most three. Projectivity forces dimension three and all eight affine labels.

There is no length-ten protocol in scope. The Griesmer bound forces check dimension one, hence the check row is the unit. The even-weight quotient has symplectic dimension eight, so logical dimension is at most four. A projective 10-point logical support satisfying moments through degree two would give a word of RM(1,4), whose possible weights are zero, eight and sixteen. Thus the frontier through length eleven consists only of the length-eight CCZ point.

There is also no length-fifteen distance-two protocol. Its nonempty parity core already requires fifteen positions, leaving no even multiplicity additions. All check syndromes are then distinct, giving distance at least three. The empty parity core has even length. Any zero-column case is already dominated by a shorter protocol.

## Extending beyond length sixteen

The paired-code domain also covers all distance-two protocols of length sixteen. A nonempty parity core there has exactly sixteen positions, so no repeated syndrome occurs. Length fifteen is excluded as above. The bound N<=8 gives logical dimension k<=7 at length sixteen.

The release has no unital supports of lengths eighteen, twenty or twenty-two. Its unique length-sixteen support is the affine four-cube. Through protocol length twenty-two the only possible nonempty parity cores are consequently the punctured cube P=F2^4 minus {0} at odd protocol lengths, and a sixteen-point affine four-flat disjoint from zero at even protocol lengths. The latter spans a five-dimensional check space and can be written as {(1,y) | y in F2^4}.

At n=17,19,21 the first core receives respectively one, two or three syndrome pairs. At n=18,20,22 the second core receives the same numbers. Every extra syndrome lies in the span of the core. If a pair were outside that span, a nonzero check functional annihilating the core but detecting that pair would have weight at most six, contradicting the check minimum weight eight.

The pair placements are finite multisets. The stabiliser of the punctured cube is GL(4,2), acting on its fifteen nonzero points. The stabiliser of the embedded affine four-flat is AGL(4,2), acting on all thirty-one nonzero points of its five-dimensional linear span. Its generators act by elementary linear changes in the four low coordinates and translations of the affine coordinate. The script analysis/verify_first_cores.py enumerates every orbit of pair placements by generator traversal and checks every logical quotient subspace independently. The orbit counts for one, two and three pairs are 1,2,4 for the punctured cube and 2,5,12 for the affine-flat core.

For n=17 through20 these cases have no projective logical subspace at all. Therefore the paired empty-core domain supplies all distance-two candidates through length twenty. The separate finite audit records the larger n=21 and22 cases as well. At n=21 there are projective candidates in the pair-placement orbits (1,1,1) and (1,2,3), with 270 and 180 nonzero logical subspaces respectively. At n=22 the corresponding positive orbits are (1,2,3) outside the affine flat, with twelve logical subspaces, and (16,16,16) inside it, with thirty. The other fourteen placement orbits at these two lengths are empty. These are raw logical-subspace counts before source automorphisms and output equivalence. They provide finite additional candidates, whose width and Pareto contribution are evaluated by the classification worker. At n=23, an extra check dimension can first have weight eight, so the restriction to the linear span of the core requires extension. At n=24 a new unital core also becomes available.

## Logical enumeration on a multiset

Fix the n check columns and their independent row space H. Work with functions on coordinate positions, including positions with equal syndromes. Form V as the nullspace of all degree-one and degree-two check evaluation rows. If zero syndromes are retained for raw counting, impose that every logical row vanishes at each such position. Check triorthogonality ensures H is a subspace of V.

For each independent check row h, the alternating bilinear form B_h(f,g)=sum_j h_j f_j g_j descends to V/H. Enumerate every subspace U of V/H that is totally isotropic for every B_h. For each U, choose representatives and form G. Check full projectivity, nonzero output and exact distance two. Isotropy and membership in V give exactly the required mixed overlaps, and independence in V/H gives full row rank. Enumeration may use stabiliser automorphisms to reduce repetition if orbit coverage is established.

The logical cubic tensor is T(f,g,l)=sum_j f_j g_j l_j on U. Its nondegenerate quotient determines the intrinsic output class. Classify this quotient with exact tensor isomorphism under GL, as in the original code. Retain the actual number of logical rows in N and in the width problem.

## Radical caution

For repeated check syndromes, restricting to a complement of the tensor radical can merge complete columns. Removing pairs of equal columns can change the distance. The physical census therefore includes degenerate logical spaces with nonzero intrinsic tensor and records their actual row count and width. For an alternating intrinsic tensor, a [constructive reduction](verification/alternating_reduction/PROOF.md) produces an exact-distance-two single-check realization with $N=w=q+1$, where $q$ is its intrinsic dimension. At even length, a nonminimal check or logical dimension permits [strict shortening](verification/alternating_reduction/STRICT_EVEN.md) by at least two inputs. This permits a certified Pareto exclusion when the shorter lengths are covered. The zero tensor is Clifford-trivial and is excluded. Any further cap on logical dimension requires a separate proof.

## Width and certification

Use the same live-row convention as the completed distance-at-least-three classification. Checks can be released after their last rotation, while every started output remains live through the final rotation. Allowed row operations preserve H inside the full row space R. For a fixed rotation order the minimum peak width is

    max_j [rank(R restricted to columns 1..j) + rank(H restricted to columns j..n) - dim(H)].

The two restrictions both include the active column j. Optimise over all orders with the exact flat search or a proved equivalent procedure. Verify each returned order by constructing a permissible row basis and counting live rows literally. Pruning requires a certified lower bound on w and an incumbent with the same intrinsic output and exact distance two.

For each certified cutoff, retain a disjoint check-code or pair-lift domain, all source identities and input hashes, counts of enumerated logical subspaces and rejected projectivity/distance cases, canonical output evidence, nondominated witnesses and exact width evidence. Begin with complete n<15 enumeration. Larger lengths require both nonempty parity cores and empty-core even-syndrome families. Record any outstanding branch explicitly until its exclusion or enumeration is verified.
