# Exact decomposition cache preserving existing output IDs

This is a design note, not an implementation change. Active enumeration and
cache schemas remain unchanged.

The physical prefix enumeration cannot be quotiented by output-tensor
equivalence. Marked flags with the same logical tensor can have different
physical embeddings and different extension spaces. Keeping one such flag can
lose descendants. This remains true when the common output is a decomposable
tensor, and when the current physical costs happen to agree. Every required
physical orbit must still be enumerated, counted, and available as a prefix.

After a raw candidate is emitted, its output can be classified more cheaply
when many candidates share a decomposable tensor. The existing centroid audit
proves that a nondegenerate symmetric trilinear tensor has a unique multiset of
indecomposable orthogonal summands. Its centroid is commutative, and the
Frobenius equation X²=X is linear over F2. Primitive idempotents, and therefore
the summands, can be obtained without exponentially enumerating the centroid.
Repeated isomorphic blocks, extension-field centroids, and basis-mixed radical
directions are covered by the hostile tests in `CENTROID_AUDIT.md`.

For each candidate:

1. Retain its entire physical logical matrix for distance and space costs.
   Form the intrinsic tensor quotient only for output identification.
2. Compute its exact indecomposable decomposition. Canonicalize each summand
   with a complete exact method, retaining the method/version and every key
   word. Small summands use the established inexpensive methods.
3. Sort the complete `(dimension, scheme, key words)` tuples, preserving
   multiplicities, and include the total intrinsic dimension and decomposition
   schema version. This full descriptor is a complete GL-equivalence invariant.
4. Look up the descriptor in a cache bound to the current output-canonicalizer
   implementation and dispatch. An entry stores a witness, its complete
   descriptor, and an **anchor output ID produced by the unchanged full tensor
   canonicalizer**. Compare the full stored descriptor, not just its digest.
5. On a cache miss, run the existing full canonicalizer once to establish that
   anchor. On a hit, reuse the anchor output ID and retain a certificate linking
   the new candidate descriptor to the entry. Keep normal per-candidate and
   aggregate census records. Publication must remain atomic and hash-bound.

Why this is exact: an isomorphism conjugates the centroid and permutes its
primitive idempotents, so it preserves the multiset of summand isomorphism
classes. Conversely, component isomorphisms for matching multisets combine to
an isomorphism of the full tensor. Thus equal descriptors imply exactly the
same old canonical output ID, provided every component key is complete. A
canonical basis for each component can also be retained to construct an
explicit tensor basis map between a new candidate and its anchor.

The anchor step is essential for key compatibility. A direct sum of canonical
component representatives is a perfectly valid new canonical convention, but
its serialized coefficients generally differ from the existing full graph's
canonically chosen basis. Concatenating component keys and labeling that result
as the existing GQ ID would split or mislabel classes. The descriptor is a
secondary lookup index; the existing lexicographic/pair-v1/line-v2 ID remains
the public classification key.

For the large unit-check length-26 levels, the physical costs simplify. With
H=<1> and physical logical dimension k, N=k+1. In every input order the last
inclusive step has full-prefix rank N and one remaining check rank, so w=N.
Projective complete columns all have the same nonzero check syndrome and
distinct logical labels, giving exact distance two and coefficient binomial(n,2).
Consequently equal-output candidates at fixed n,k have identical Pareto costs.
One witness suffices in the eventual frontier, and width/output work can be
shared. The full native orbit census and the expected per-candidate receipt
count still cannot be silently reduced. Physical radical rows remain counted
in k,N,w; intrinsic dimension must not replace physical k in those formulas.

Across different physical k or general H, equal output does not imply equal
physical costs. A tensor-cache hit transfers only the output classification.
Every required physical cost must still be verified or eliminated by an
independently justified dominance bound. Likewise, outputs of prefixes cannot
be discarded just because their present costs are dominated: descendant
possibilities belong to the physical flag.

The possible speedup is approximately the reduction from repeated whole-tensor
calls to one whole-tensor call per new descriptor, plus the smaller component
calls. There is no promised speedup for indecomposable tensors, and centroid
dimension or contraction ranks alone are incomplete invariants. The real
length-28 and length-30 benchmark tensors have scalar centroids and are
indecomposable, demonstrating that large full canonicalizations remain
necessary. No empirical decomposable/repeated fraction is claimed for the
unfinished length-26 levels.
