# Exact intrinsic normalizer review

Reviewed native source SHA-256: `79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc`.
The prototype covers radical-free tensors in 1–16 intrinsic coordinates. It
returns an exact canonical tensor on its invariant bounded branch; otherwise it
returns an explicit unresolved result without a basis or key.

The interleaved reader includes diagonal, repeated-index and distinct-index
coefficients. A pair coefficient fills both `T(e_i,e_i,e_j)` and
`T(e_i,e_j,e_j)`. This is precisely the GL-invariant identity
`T(x,x,y)=T(x,y,y)` obeyed by these protocol tensors. The writer uses the same
identity. Rank-zero contraction rejection excludes every nonzero radical
vector, rather than merely checking the coordinate contractions separately.

The contraction rank classes, whole rare-class translation histograms, and
integer XOR-convolution refinements are GL invariant. A refinement retains its
previous color, so unchanged class count means no class split. Class ordering
uses size and invariant signature only. Whole classes are accepted or skipped
according to rank increase of their span, also invariant. Thus both the chosen
colored set and the bounded/fallback branch are invariant under every basis
change. The limits 128, 12, 3, 256 and 1024 are fixed algorithm parameters;
resource exhaustion must never replace them by an input-dependent branch.

Let A be the selected primal spanning set and B its distinct pair contractions,
including diagonal contractions and zero where present. Radical-freeness makes
B span the dual: an annihilator of all pair contractions on A annihilates T on
all arguments. The evaluation edges between A and B identify every linear
relation in A and B. Consequently a colored graph isomorphism extends uniquely
to a linear map of the primal space and its contragredient map on the dual.
Distinct pair/diagonal gadget colors enforce the entire contraction map on A,
which by bilinearity determines T. Conversely every tensor isomorphism acts on
the invariant colored sets and all gadgets. Graph isomorphism therefore equals
GL tensor equivalence exactly. Reading a greedy primal basis in canonical graph
label order gives the same serialized tensor even when the graph has nontrivial
automorphisms.

For q≤16, array indices and shifts fit their unsigned types. Each Walsh input is
an indicator on at most 2^16 points; transformed products have magnitude at most
2^32 and a subsequent unnormalized transform has magnitude at most 2^48. Signed
64-bit arithmetic is sufficient. The selected graph uses at most 1024 primal
vertices, 524800 pair gadgets and 65536 dual vertices; it does not construct the
full 4^q tensor graph. Checked Bliss certificate guards remain linked. These
are correctness bounds, not a promise of short graph-isomorphism runtime.

`independent-audit.json` records exhaustive comparison of all 14,945
radical-free tensors through q4, plus 240 q5/q6 cases, against the original exact
lexicographic canonicalizer. The resulting old/new class maps are bijective.
All 3,018 historical bounded abstract witnesses replay using a separate tensor
decoder. All four historical fallback classes retain their branch under six
fresh GL changes each. Additional alternating and repeated-index cases through
q16 pass, as do malformed/radical input rejection checks.

The historical fallback is valid only when its words have first been obtained
from the fixed legacy canonicalizer for that dimension. Arbitrary input words
on an unresolved branch cannot be used as a class key. All future legacy
receipts must pass through the same versioned intrinsic normalization rule.
Equivalent tensors cannot choose opposite branches; if independently altered
rules were mixed, false splits would become possible. An unresolved q15 case
has no legacy fallback until a separately reviewed canonicalizer resolves it.
Certified physical k, matrices, N and w remain unchanged by normalization.
