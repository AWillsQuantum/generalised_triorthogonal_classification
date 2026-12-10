# Exact optimisation and reusable coverage

Let H be the stabiliser row space, R the full row space, r=dim H and k=dim R−r. A physical slot in this model holds an active row of the logical distillation circuit. A check may be measured after its final nonzero column, and each output stays live from its first nonzero column through the last rotation. Binary invertible changes of check basis, changes of representatives of R/H and invertible changes of output basis are allowed. CNOT+S output equivalence absorbs the logical change of basis. Every width below is for this resource model.

## Optimising the row presentation

In any column order, let P_j be the first j columns and T_j the columns from j through n. At least rank(R restricted to P_j) rows have started. At most r−rank(H restricted to T_j) checks have finished strictly before j. Thus their difference bounds the live width from below.

Both counts can be attained at every rotation with the same basis. First echelonise checks on their rightmost bit and take the resulting basis in order of increasing rightmost bit. In this sequence cancel each repeated leftmost pivot against an earlier accepted check. This leaves the rightmost pivots distinct and unchanged. Append output representatives in any independent quotient basis and similarly cancel repeated leftmost pivots against any earlier row. Distinct leftmost pivots realise the prefix-rank count, and distinct check rightmost pivots realise every check suffix rank. This constructive procedure is implemented in verification/width.py. The fixed-order optimum is consequently

    max_j (rank(R|P_j) + rank(H|T_j) − r).

The two sets contain j. Using disjoint sides of a cut can undercount the qubits needed at a rotation.

## Optimising rotation order

Once a prefix spans an unprocessed full column, that column can be processed immediately. Its prefix rank is unchanged, and moving it earlier removes it from subsequent suffixes. The rank sum never exceeds the former peak. Zero columns can go first. Consequently some optimum saturates each full-column span before its next rank increase. There are N=k+r such increments. For a closed prefix F, adding a rank before saturating gives transition cost rank(F)+1+rank(H restricted to the complement of F)−r. Searching all successors is exact. Independently, a reverse search enumerates all codimension-one predecessors inside a flat by intersecting with each kernel of a nonzero functional on its span. Keep precisely intersections attaining the predecessor rank. Both searches memoise failed flats. Only exhaustive failure or a proved bound is negative evidence. For each positive, retain a column order, constructive rows and their literal live profile.

## What is inherited from the published classification

The complete finite output–exact-distance partition is reusable. Every nonempty key in a finite domain has an old minimal (n,N) pair. The original exhaustion thus excludes every key absent from its 67 nonempty sectors, including all outputs of dimension above seven and all distances above five within this family. This deduction depends on the released source-completeness premises. It does not restrict the mathematical domain by imposing a new dimension bound.

For any fixed order the rank formula is nondecreasing as R grows with H held fixed. Consequently restriction to an exact-distance-preserving complement to the output radical, as proved in the release, cannot increase optimised width. Removing a zero column cannot enlarge any live interval and preserves exact distance; its length strictly decreases. Support canonicalisation, exact coordinate permutations and actual absence proofs carry over. A pointwise or blockwise exclusion solely by the old objectives must be justified with a new lower bound on w. A feasible incumbent with (n',N')≤(n,N) and width u allows exclusion of any candidate proved to have w≥u, retaining one witness at a tie. Incumbents may later be dominated without invalidating such exclusions.
