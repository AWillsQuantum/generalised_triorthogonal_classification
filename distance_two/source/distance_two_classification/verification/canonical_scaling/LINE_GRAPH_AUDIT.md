# Exact line-gadget tensor canonicalization

The prototype `tensor_line_graph.hpp` is a complete invariant for every symmetric binary coordinate-cube tensor under GL(q,2). It includes general T and controlled-S terms, alternating tensors, and degenerate tensors. The smaller graph changes canonical keys, so it requires an explicit key-scheme version.

Write D(a)=T(a,a,-). Trilinearity in characteristic two makes D linear. For the projective line L={a,b,c=a+b}, define

    K(L) = T(a,b,-) + D(a) + D(b).

This is independent of the selected pair: T(a,c,-)=D(a)+T(a,b,-), so T(a,c,-)+D(a)+D(c) equals the same K(L). The third pair gives the same result. Equivalently, K(L) is the sum of the contractions from all three unordered pairs on the line. For the coordinate-cube representation used by the worker, it can be computed by parity of `(word(a) | word(b)) & label(i)` for each component i.

The graph retains nonzero primal vertices, nonzero dual vertices and a separately colored zero dual vertex. Pairing-value-one edges force every graph isomorphism to act by an invertible linear map A on the primal space and its contragredient on the dual space, by the same argument as the audited pair graph. A diagonal gadget joins a to D(a). A line gadget joins all three primal points in L and the dual point K(L). Its distinct color separates it from diagonal gadgets. The primal neighbor set determines every line gadget uniquely.

A graph isomorphism preserves D and K under these linear actions. It therefore preserves every off-diagonal contraction via

    T(a,b,-) = K({a,b,a+b}) + D(a) + D(b).

Diagonal contractions are explicit and zero-vector arguments follow from trilinearity. Thus graph isomorphism implies tensor isomorphism. Conversely a tensor isomorphism preserves every graph vertex, color and edge. The canonical-primal-order basis selection and full packed tensor key then have exactly the same correctness proof as the previous graph. This proof does not rely on alternation or a nonzero-radical assumption.

For s=2^q, there are (s-1)(s-2)/6 projective lines. The new graph has

    vertices = 3s - 2 + (s-1)(s-2)/6,
    edges    = s(s-1)/2 + 2(s-1) + 4(s-1)(s-2)/6.

The leading vertex term is one third of the pair graph's. The leading edge term is 7/12 of the pair graph's. The exponential scaling remains 4^q.

The independent audit reuses the earlier test specification with this header. It compares all 16,522 tensors through dimension four against the old exact canonicalizer, obtaining the same 2,4,10,23 orbit partitions. Additional tests cover random and degenerate cases at dimensions five and six, basis transformations and column permutations through dimension nine, complete coefficient replay in the returned basis, and 45 intrinsic-quotient checks. All 17,691 graph-key checks and 676 transformations pass. Records are in `audit-line-graph.json` and its build manifest.

At q=12, the same four-CCZ tensor used for the previous pair-graph benchmark passes the basis-change test. The line graph uses 2,806,441 vertices and 19,571,370 edges. Two canonicalizations took 108.2 seconds with 4.47 GB peak RSS, compared with 255.9 seconds and 7.55 GB for the previous pair graph on the same tensor. These are measurements on this laptop, not upper bounds for all tensors.

A q=13 test also passes on a projective length-28 selfdual binary code with one unit check and thirteen logical rows. It has a nondegenerate alternating output tensor. The graph has 11,205,289 vertices and 78,289,578 edges. Two basis-equivalent canonicalizations took 141.6 seconds with 12.64 GB peak RSS. The logical rows and deterministic construction are retained in `benchmark-q13-selfdual.json` and `benchmark_line_graph.cpp`. This is a test witness, not a completed length-28 classification.

For production q=12, all graph indices, per-vertex degrees, coefficient masks and complete multiword keys fit the existing types. At q=13 the implementation is also directly exercised. The header's upper guard of 16 only bounds its own graph vertex indices and shifts; it is not a claim that the full Bliss implementation or available memory is ready for q=16. The q=16 graph exceeds 2^32 total edges and requires a separate review of global certificate/export counters.

The proposed production dispatch preserves the previous canonicalizer for intrinsic q<=11 and uses the explicitly named `line-product-graph-v2` scheme for intrinsic q>=12. This branch condition is invariant under output equivalence. There are no existing q=12 production output keys to reassign. The production copy may mechanically rename the function to `tensor_line_graph_canonical` to coexist with the previous header; that rename changes no graph operation. Arbitrary mixing of pair-graph and line-graph keys in one intrinsic dimension would be incorrect unless an explicit equivalence map normalizes them.

No production files were modified by this audit. `line-graph-certification.json` binds the prototype, test results, source hashes and build manifests.
