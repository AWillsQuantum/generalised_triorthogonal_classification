# Distributed exact q11 union

This directory changes storage and reduction of the already reviewed projective
unit-check descent. It introduces no new enumeration or pruning. The active
length-30 authority is `production-plan.json`: 472 disjoint groups of at most
16 original native ranges, covering all 7,529 ranges exactly once. Engaging
original, Engaging pool continuation, and retained Perlmutter ranges are
separate authorities. Transferred replica receipts are excluded.

`run_leaf.py` invokes `leaf.py` and then a **fresh independent original-source
replay** from `verification/projective_distributed/replay_leaf.py`. Each job
checks its original parent slice, payload, admissible-functional incidence,
compressed bytes, decoded native bytes, exact key/Aut encoding and sorted union.
The temporary per-range files are disposable derived data; original native
streams and their receipts remain unchanged. A leaf is only a selected-source
result, never a complete q11 census.

`combine.py` merges disjoint leaf/component authorities. Its independent
counterpart, `replay_union.py`, requires caller-pinned independent child
certificates and actual sorted child union files, verifies the exact union and
cross-source Aut consistency, and rechecks physical rows and intrinsic ranks.
Partial masses must never be added to obtain a global mass: each globally
unique key is counted once. A complete certificate additionally requires every
original range and the exact projective mass from the complete parent
incidence. Native canonical-key and automorphism semantics remain an explicit
trust boundary in the separately source-audited original canonicalizer.

The fixed record is unchanged: `(k+3)` big-endian uint32 key words, followed by
one big-endian uint128 automorphism order. For n30/k11 this is 72 bytes, of which
the first 56 bytes are the exact marked key. Canonical physical representatives
use the complete RREF of R, dropping its leading pivot row; the unit check has
coefficient one there. The 44-byte logical record is exactly bytes `[12:56]` of
the canonical record. Zero and degenerate outputs stay in the corpus.

`build_export.py`, `publish_fixed.py`, and the independent `verify_fixed.py`
produce and replay this compact physical corpus without needing huge JSONL
renderings. Complete and partial publications have distinct schemas:

- `d2-projective-distributed-fixed-complete-v1` requires complete ancestry.
- `d2-projective-distributed-fixed-cohort-v1` requires explicit `--partial`;
  verification requires `--allow-partial`. It supports positive discovery only.

The physical count/mass of a partial cohort cannot certify an absence or global
completeness, even if its mass coincidentally equals the full mass. The n16
wrapper regression explicitly exercises that case.

The immutable production snapshot is
`staging/compact-distributed-b65218303ac37e8b`, whose manifest SHA256 is
`b65218303ac37e8b7d2e32284cd86fffc3650d8e62c928c2dc83520dc2772ed5`.
Both original native binaries are the same Linux artifact with SHA256
`98e37345dea1b234c8f8a7b68e41b1e4387d406d7b780f4b58e149ac24f8ca5b`.
The source plan hash is
`ee7cf262351bef5204209bdffac5341b44bde6e6fcf5fed364eb7a1792b22868`.

Validation evidence:

- `validation/n16-complete-v2`: original and new canonical bytes/mass agree.
- `validation/n16-fixed-v1`: logical bytes agree with the original pipeline.
- `verification/projective_distributed/wrapper-validation-v1`: complete/partial
  controls and eleven coherent source/byte/scope faults.
- `results/perlmutter/compact-development-62920946`: portable 32-range benchmark,
  26,560,242 occurrences reduced to 23,391,008 exact flags; independent source
  replay and physical validation passed in 222 seconds at eight leaf workers.
- `verification/projective_distributed/composition-math-review.json`: independent
  proof/source review of the composition and fixed-record publication.

The active goal stops at length 30. These jobs perform no classification above
that length. Registry entries and exact command lines are in `cluster/`.

## Final length-30 publication

The production source snapshot is `compact-distributed-b65218303ac37e8b`.
`production-plan.json` assigns all 7,529 original native ranges to 472 disjoint
source groups: 451 on Engaging and 21 on Perlmutter. A completed group requires
both its exact union and a fresh independent replay of its original compressed
native bytes, parent payload and incidence. Failed temporary-file checks never
publish a completion receipt.

`finish_component.py` joins caller-pinned completed groups without making a
whole-domain claim. Large components contain about 100 million flags; the
updated launch wrapper gives these joins a finite 7,100-second controller budget
inside a two-hour allocation. A sealed producer checkpoint may be reused, but
its independent composition check is still required. `submit_components.py`
only schedules disjoint complete groups and records each allocation centrally.

`finish_global.py` requires every original source group and delegates the full
join and ancestry audit to the frozen `combine.py` and `replay_union.py` with
`--complete`. The independent verifier checks all range coverage, exact set and
automorphism-order equality, physical matrices, intrinsic ranks, and the exact
parent-incidence mass. Matching the mass alone is insufficient.

The stable final destination is `results/unit30-q11-complete/`, first on
Engaging pool storage and then replicated to Perlmutter and this laptop.
`publish_available.py` publishes `availability.json` last. Its `status` is
`PASS`, and its `files` mapping binds `compact/manifest.json`,
`compact/independent.json`, `compact/union.bin`, `compact/ranks.bin`,
`ancestry-audit.json`, and `parent-index.json`. Downstream consumers must check
those actual byte hashes. Directory presence is not a completion signal.

The canonical records remain 72 bytes: fourteen big-endian uint32 key words
followed by a big-endian uint128 automorphism order. The logical record is the
44-byte slice `[12:56]`; the separate fixed exporter and independent verifier
retain its exact canonical order. All projective flags, including zero and
degenerate tensors, remain in the physical census. Tensor normalization and
Pareto completion are separate certificates.

`verification/canonical_transfer/` supplies an independently reviewed reversible
byte transpose with zstd chunks. It preserves the complete original SHA256 and
only changes transport encoding; the official canonical file is unchanged.
The frozen release is recorded in `cluster/canonical-transfer-release.json`.
