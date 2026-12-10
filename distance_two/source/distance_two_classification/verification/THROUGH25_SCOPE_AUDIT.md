# Independent cutoff-25 chain and semantic audit

The audit found no scope, output-equivalence, or three-cost Pareto defect in the
certified result through input length 25. This statement concerns the released
projective complete-column convention and nonzero intrinsic magic outputs
specified in `METHOD.md`. It does not broaden the result to arbitrary padded
nonprojective matrices. Length 26 remains explicitly incomplete in the source
progress record.

`audit_through25.py` imports no production merger, tensor canonicalizer, or width
solver. Its machine-readable result is `through25-chain-audit.json`. It checked
all 33 immediate evidence links in the through20, through24, and through25
certificate chain; all hashes match. It also checked the source-domain receipt
hashes and reconstructed the interval manifests from the full check-space
catalogues. Every eligible check space and every physical logical dimension
1<=k<=floor(n/2)-r occurs. No restriction to distance-three output classes or to
nondegenerate physical logical spaces is present.

The logical-domain bound follows because the full row space is totally isotropic
for a nonsingular diagonal form over a sufficiently large characteristic-two
extension field: full support of H permits a check word over that field with no
zero coordinate. Therefore 2N<=n, including physical tensor-radical directions.
Removing a zero complete column preserves exact distance two and strictly
improves n, which justifies the full-support restriction. Distinct check
syndromes cannot give distance two; distinct *complete* columns can and do have
repeated check syndromes. The general check-space enumeration includes these
repetitions, even when the odd-multiplicity parity core is empty.

The audit checked 6,843 stored task receipts, including replicas, and the
candidate counts and exact summed orbit weights in each. The 192 length-25
exclusions were independently recomputed using the separate verification
linear algebra. Together with 100 enumerated tasks, they cover all 292
length-25 tasks. Projectivity and zero-output exclusions are used solely to
exclude qualifying candidates; they do not assert an empty isotropic census.

The Pareto sets were independently reconstructed from the lower certified
frontier and every candidate in the completed task receipts, using sets of
triples and explicit strict dominance in all three costs (n,N,w). They exactly
match the published 59 rows through 20 and 519 rows through 24 and 25. Equal
triples are retained once; incomparable triples of the same output would both
be retained. Source records from length 26 cannot suppress a row at length at
most 25, because their larger n prevents dominance. The cutoff-25 view also
matches the source progress record after filtering by n<=25.

The output partition is the intrinsic symmetric trilinear coordinate-cube
tensor, with repeated indices preserving its linear and quadratic parity
coefficients. These determine the phase polynomial modulo S and diagonal
Cliffords generated with CNOT; logical basis changes give GL equivalence. The
intrinsic quotient removes Clifford-only output factors solely for class
identification. Actual physical logical rows remain in N and w. The existing
exact canonicalization proofs and regressions apply unchanged: lexicographic
keys through intrinsic dimension six and the primal/dual pair graph through
eleven. No intrinsic dimension twelve is possible by length 25, so the new
line-graph scheme cannot mix keys in this certificate chain. The audit verified
every listed key's dimension, complete word count, padding, scheme, and ID
encoding; it did not rerun the expensive graph canonicalizations. Their
separate bound evidence includes local/cluster agreement for all fifteen
intrinsic-eleven frontier outputs.

All 519 listed full matrices were independently checked for rank, distinct
complete columns, mixed trilinear conditions, exact distance two, error
coefficient, and intrinsic tensor dimension. The published schedules preserve
the row-space flag and attain the claimed width both by literal row lifetimes
and by the basis-independent prefix/suffix rank formula. Each row also has its
matching independently generated forward-search NO decision at w-1 and YES
decision at w in the hash-bound witness audit. This audit validates those
existing lower-bound records rather than redundantly rerunning the exact
search. No frontier witness has physical tensor-radical directions, but the
completed enumeration and prior hostile tests include such directions.

This is an audit of the complete evidence chain and its scientific meaning,
not a second execution of the entire check-space and logical-orbit census.
The separate unit-check symplectic audit supplies an additional independent
closed-form census check through input length 28.
