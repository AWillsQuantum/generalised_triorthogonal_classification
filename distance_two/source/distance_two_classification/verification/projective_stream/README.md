# Independent streamed ancestry verification

`audit.py` independently reconstructs the exact union of native child flags,
checks complete ordered parent/range coverage and every payload/receipt/output
hash, counts admissible hyperplanes and the projective incidence mass, and
compares the resulting ledger and raw records with the published producer.
Every unique physical matrix is independently checked by `physical.cpp`, using
low-pivot elimination, direct coordinate parity and cubic contraction rank.
Zero-output projective flags remain in the complete ledger.

The audit explicitly relies on the separately reviewed and source-bound native
marked-code canonicalizer for canonical keys and automorphism orders. It does
not claim to recanonicalize every flag with the old full-codeword graph. The
complete ancestor ledger is pinned to an independently verified anchor, and
the caller also pins the final producer proof, native build and physical audit
build. Each run creates a fresh private SQLite union; an existing producer or
audit database is never accepted as authority. Audit certificates are immutable.

`n28-launch.json` records the exact successful command for the q12-anchored
verification of all q11 and q10 flags. `n28-q10-audit.json` verifies96,825 q11
flags and835,370 q10 flags. The q10 union replays46,426,961 native occurrences
in12,104 ranges. Its certificate can be the pinned anchor for a later q9 audit,
so prior levels do not need to be replayed repeatedly.

`validate.py` covers the entire n16 projective descent through empty levels,
including the zero-output q4 flag, and rejects range gaps, altered source
closures, native hashes, physical rows, intrinsic ranks, incidence and target
proof pins. The source and validation digests are recorded in the certificates.
