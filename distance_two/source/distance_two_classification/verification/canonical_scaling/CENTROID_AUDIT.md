# Exact centroid reduction and canonical component ordering

This reduction applies after quotienting the tensor radical. It does not change the physical protocol matrix or its space costs. It is isolated research for future canonicalization schemes; the current lexicographic, pair-graph and line-graph production dispatch remains unchanged.

Let T be a nondegenerate symmetric trilinear form on V over F2. Its centroid Z consists of the endomorphisms X satisfying

    T(Xa,b,c) = T(a,Xb,c) = T(a,b,Xc)

for every a,b,c. These are linear equations in the matrix entries of X. Symmetry means that checking equality between the first two slots for every ordered basis triple also checks the third slot. The identity belongs to Z.

## Why idempotents require only linear algebra

For X,Y in Z, move the operators through the three tensor slots in two different orders:

    T(XYa,b,c) = T(Ya,Xb,c) = T(a,Xb,Yc) = T(a,b,XYc),
    T(XYa,b,c) = T(Ya,b,Xc) = T(a,Yb,Xc) = T(a,b,YXc).

Nondegeneracy gives XY=YX. The same identities show that XY is again in Z. Thus Z is a finite commutative unital F2-algebra. Its Frobenius map X->X^2 is F2-linear because cross terms cancel. The full set of idempotents is precisely the kernel of the linear map X->X^2-X on Z.

Compute a basis Z_i of the centroid by Gaussian elimination. Compute each matrix Z_i^2+Z_i, then find all linear relations between these matrices. Each relation gives an idempotent. This is polynomial-size linear algebra on at most q^2 variables. It completely replaces enumeration of 2^dim(Z) centroid elements. A centroid with dimension greater than one need not split: an extension field has only the idempotents zero and identity.

## Why the final decomposition is unique

For an idempotent e, V=im(e) direct-sum ker(e). Mixed tensor terms vanish since

    T(ea,(1-e)b,c) = T(a,e(1-e)b,c) = 0.

Thus e gives an orthogonal tensor decomposition. Conversely, the projection onto either summand of any orthogonal decomposition belongs to Z and is idempotent. Since T is nondegenerate, its direct summands are nondegenerate as well.

In a finite commutative algebra, its idempotents form a finite Boolean algebra: addition is symmetric difference, multiplication is intersection, and complement is 1-e. Its minimal nonzero elements, or atoms, are unique. They are pairwise orthogonal and sum to the identity. Every idempotent is a unique sum of atoms. The images of these primitive idempotents are therefore the unique orthogonal indecomposable tensor summands, up to their order. Recursively splitting by any nontrivial idempotent reaches the same summands. Repeated isomorphic summands cause permutations of the summands, not an ambiguity in their underlying primitive subspaces.

A tensor isomorphism conjugates the centroids and permutes their primitive idempotents. Canonicalize each primitive component with a complete canonicalizer, retain its dimension, and sort the resulting `(dimension, complete_key)` pairs with multiplicity. This sorted sequence is a complete invariant. Equality permits componentwise isomorphisms that combine into a global isomorphism. Concatenating the correspondingly ordered canonical component bases gives a complete canonical tensor coefficient array, because every coefficient crossing components is zero. Equal components can be ordered arbitrarily: exchanging identical canonical blocks leaves the coefficient array unchanged.

For a degenerate tensor, first split off its radical as in the existing worker. The induced nondegenerate quotient has the decomposition above. The radical dimension can be appended when classifying tensors at fixed total dimension. The protocol's non-Clifford output convention uses the intrinsic quotient while retaining all original physical logical rows for N and w.

## Independent hostile tests

`centroid_linear.py` implements the centroid and Frobenius-kernel calculation with Python integer bit matrices. It independently verifies commutativity, idempotency, complementary image/kernel ranks and every mixed tensor coefficient at each split. Twenty-five heavily basis-mixed direct sums at dimensions 12 through 16 yield identical sorted small-component canonical keys. The indecomposable q=13 selfdual sample has centroid dimension one and correctly remains a single component.

`centroid_hostile.py` adds the following cases.

- Sixteen basis-mixed extension-field tests use T=Tr(det) on F_(2^d)^3 for d=2,3,4,5. Their centroids have dimensions d and every nonzero centroid element is invertible. Their idempotent spaces have dimension one, so the tensors remain indecomposable even when the centroid dimension exceeds one.
- A nonalternating controlled-S tensor has centroid F4, including an explicit check that its three nonzero centroid elements are invertible and that it does not split.
- Twenty repeated- and mixed-component tests include repeated CCZ blocks, repeated degree-two and degree-three extension-field blocks, and mixed F4/F8 blocks. After arbitrary basis mixing, the recovered primitive physical subspaces equal the planted subspaces exactly, up to order. These tests reach total dimension 18.
- Twenty radical tests append three physically independent zero-tensor directions, mix all logical rows, take an arbitrary intrinsic complement and recover the same planted components modulo the physical radical.
- Eight additional tests shuffle repeated isomorphic and nonisomorphic small blocks, mix their bases and verify identical sorted complete component keys.

All tests pass. The field polynomials are checked by verifying that multiplication by every nonzero field element permutes the whole field, so irreducibility is not an unverified assumption. The larger algebra tests use Python's unrestricted row-bit representation; they do not widen the production worker's 64-bit physical masks.

An indecomposable component still requires a complete tensor canonicalizer. This reduction alone is not a replacement for the line graph on every tensor. Moreover, its composite canonical keys generally differ from existing graph keys. It may be introduced only with a new, consistently selected scheme, or as an exact equivalence/cache descriptor that maps back to the established scheme. No existing output IDs are silently replaced by this prototype.
