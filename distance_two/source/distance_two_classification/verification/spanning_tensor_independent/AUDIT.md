# Exact small spanning graph

This independent review concerns `verification/spanning_tensor/group.cpp` as
hashed by `audit.json`. It changes no production canonicalization or output ID.

Let (T:V^3\to\mathbf F_2) be the symmetric trilinear parity tensor after
quotienting its radical. The selected primal set (A\subset V\setminus\{0\})
spans (V). The selection in the reviewed code is invariant: contraction ranks,
whole rank classes, the histograms of ranks at (v+s) over a whole class, class
cardinalities, lexicographic signature ordering, and the rank contributed by a
whole class are all invariant under a linear change of coordinates. No tied
class is truncated. Skipping a class already contained in the current span is
also invariant. Exceeding the fixed cap therefore has the same outcome on
equivalent tensors.

Let (B=\{T(a,b,-):a,b\in A\}\), with duplicates removed and zero retained if
it occurs. Since (A) spans, the span of (B) equals the span of all
contractions. Its annihilator is precisely the radical of (T), so (B)
spans (V^*).

The graph separates primal, dual, diagonal gadget, and distinct-pair gadget
vertices by colors. Its primal-dual edges encode evaluation. Suppose a graph
isomorphism gives bijections (f:A\to A'), (g:B\to B'). A sum of elements
of (A) is zero exactly when its evaluations against every element of (B)
are zero. Evaluation preservation, and the fact that (B') spans, show that
the bijection preserves all linear relations. Thus (f) extends uniquely to
an invertible linear map (F:V\to V'). Evaluation then forces (g) to be its
contragredient action on covectors. The pair and diagonal gadgets imply

\[
T'(Fa,Fb,Fc)=T(a,b,c)\quad(a,b,c\in A).
\]

Spanning and trilinearity extend this identity to all of (V). Conversely,
every tensor equivalence preserves the invariant selection and induces a
graph isomorphism. The graph is therefore an exact equivalence encoding,
including nonalternating tensors and repeated-index entries.

Sorting selected primal vertices by their canonical graph labels and greedily
taking independent vectors produces a basis. Although a graph automorphism
can change the chosen vectors, it preserves the tensor, so the resulting
complete coefficient vector is canonical. The reported basis in original
logical coordinates also provides an independently replayable equivalence
witness. Radical logical directions are removed only for output equivalence;
physical rows and their footprint costs must remain in protocol records.

The independent test rebuilds the full ordered cubic tensor, checks the
reported basis spans the radical quotient, and compares its coefficient
serialization. It passes 133 cases: 34 bases/permutations of the real
30-column intrinsic-dimension-14 witness, plus nonalternating and
radical-bearing cases. The real witness has 45 selected primal vectors and
1,305 graph vertices. All transformations give the same key and size; a cap
of one gives invariant explicit fallback for every tested case.

A fixed hybrid rule for future intrinsic dimensions at least 14 can use this
graph when the invariant cap succeeds, and the full checked line graph when
it fails. Both branches are exact, and the invariant branch decision prevents
splitting an equivalence class. Its cap, signature construction, graph colors,
coefficient order, and fallback must be fixed and named in a new scheme.
Existing dimensions at most 13 retain their current IDs; using this key to
group them requires one existing-scheme anchor per group. Concatenating a new
small-graph key with an old scheme name would be an unjustified ID migration.
