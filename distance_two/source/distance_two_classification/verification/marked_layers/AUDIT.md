# Independent invariant-layer marked-code graph audit

The isolated `baseline/marked_layers` graph preserves exactly the marked-code
isomorphism relation and its full coordinate automorphism group. No additional
assumption of projectivity, nondegeneracy, or nonzero H is needed.

For a binary code C, let S(C) consist of all positive-weight codewords through
the first complete weight layer whose cumulative span equals C. For C=0 take
S(C) empty. Coordinate permutations preserve weights, linear dependence, and
the threshold, so S is invariant. For a flag H⊆R, use word vertices
U=S(H)∪S(R), coordinate vertices of a separate color, and incidence edges.
Color a word vertex according to whether it belongs to H. Deduplicate the
union by its actual codeword.

Every marked-code coordinate isomorphism preserves this graph. Conversely,
every color-preserving graph isomorphism induces a coordinate permutation and
maps span(U)=R and span(U∩H)=H, because S(R) and S(H) respectively lie in these
sets. Thus it preserves the complete flag. Each word has a distinct coordinate
support, so a graph automorphism fixing all coordinates fixes every word
vertex. There is no extra graph-group kernel. Repeated coordinate columns
produce their genuine coordinate permutations. Empty H, H=R, and R=0 are all
covered, including the full symmetric group on isolated coordinates when R=0.
The zero word is unnecessary. Truncating within a tied weight layer would break
the invariant selection and is not done by the implementation.

The generated implementation was inspected directly. Full codeword enumeration
uses the H basis before logical rows, so the first 2^r words are exactly H. Its
rank loop processes the entire chosen layer even after the target rank is
reached. Membership colors are determined by H, rather than by which selection
added a word. The canonical coordinate ordering is followed by RREF encoding of
the **entire** H and R. Hence the returned key remains a complete canonical
form, even though its bytes need not match the old full-codeword graph.

The augmentation parent criterion is unchanged: it compares the invariant
multiset of H-coset weight profiles over all hyperplanes. Replacing the graph
does not change that criterion. Exact graph automorphism generators induce the
same full quotient group, so extension-vector orbits and child orbit weights
are preserved. Child keys still deduplicate the exact marked-code relation.
The small-group optimization and its support-kernel order calculation therefore
remain valid. No target-dependent filter was introduced, and the complete
prefix callback still retains all isotropic states for later dimensions.

Canonical representatives, child ordering, and physical matrix schedules may
change. Source hashes and worker hashes must therefore place the new raw data
in a separate cache/snapshot namespace. The downstream output tensor scheme
is unchanged; output classes, exact distances, optimal widths, and Pareto
triples are invariant under the flag isomorphisms just proved. Reusing an old
matrix's cached width by array index or native representative order would be
invalid. The existing staged cache identity includes the worker and full raw
record and therefore separates these cases.

The kernel's regression exhausts all 594 flags through ambient dimension four,
adds 180 larger random flags, checks coordinate transformations and exact group
orders, and compares all 247 orbit classes in 35 complete prefix levels after
recanonicalizing with the old graph. Its further complete through16 regression
compares all 103 censuses and all 20 candidate orbits, tensor keys, and optimal
widths. Independently, `audit_frontier.py` checks all 519 certified cutoff-25
physical flags, each under changes of both bases, logical-plus-check additions,
and coordinate permutations. The complete old/new key equivalence relation and
exact group orders agree in all 1,038 calls. The fixture set's total word
vertices decrease from 541,552 to 64,784. Results and source/binary hashes are
in `frontier-audit.json`.

No mathematical blocker was found. This audit does not assert a runtime bound
or that the source-domain/orbit-count explosion has been removed; the code
still enumerates all codewords before selecting its smaller graph.
