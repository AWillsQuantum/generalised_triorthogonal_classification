# Isolated length 30/31 workers

These binaries extend the reviewed marked-layer raw enumeration to input
length at most 31 and physical logical dimension at most 14. They do not
replace any active length 26–29 binary. They are building blocks for the
complete check-space domains; this directory does not claim a completed
length-30 or length-31 classification.

The raw CLI is:

```
raw-worker-length31 n maximum_logical_dimension check_rows...
```

`D2_PREFIX_THREADS=1..256` controls augmentation threads. The output remains
the complete full-isotropic-orbit census and projective nonzero exact-distance-2
raw candidates at every requested level. All physical logical rows, including
tensor-radical directions, are retained. The worker rejects check bits outside
`n`, unsupported dimensions, and a requested total physical dimension above
`floor(n/2)`. The marked-layer canonicalizer is byte-identical to the reviewed
length-29 source. The row masks use 64 bits; mathematical/domain limits below
keep all operations strictly within those widths.

The tensor CLI is:

```
tensor-worker-length31 [--witness] k logical_rows...
```

The default result has the same three JSON fields as the existing tensor
worker: `intrinsic_k`, `canonicalization`, and `output_words`. It preserves
`lexicographic` through intrinsic dimension 6,
`pairing-product-graph-v1` through 11, and `line-product-graph-v2` through 13.
The two legacy graph headers are exact copies of the active headers. The
tensor API operates on physical parity masks; its logical-dimension cap is
14, while the raw protocol worker enforces the input-length scope.

At intrinsic dimension 14, the explicitly new scheme is
`invariant-spanning-or-line-graph-v1`. It first chooses whole invariant
contraction-rank/signature classes, using the fixed seed cap 128 and primal
cap 128. If those classes span within the cap, it uses the exact spanning
graph. Otherwise it uses the full line graph linked to checked Bliss. Both
the selection and the failure decision are invariant under GL, so equivalent
tensors always take the same branch. The graph colors, signature ordering,
two caps and fallback are part of the versioned scheme. No q<=13 ID changes.
Future adapters must explicitly accept this q14 scheme; an old adapter that
rejects it must not have the result relabeled as an old scheme.

Every tensor result is replayed from actual physical parity products in the
returned quotient basis before publication. `--witness` additionally reports
that basis in the original physical logical rows, the chosen branch, the
small-graph size, and the guarded certificate peak. The basis has been
independently replayed against the full ordered cubic tensor in the audit.

Build from the existing verified native dependency build and a production
checked-Bliss build:

```
python3 distance_two_classification/baseline/length30_31/build.py \
  --native PATH_TO_NATIVE_SOURCE \
  --native-build PATH_TO_VERIFIED_NATIVE_BUILD \
  --checked-bliss-build PATH_TO_CHECKED_BLISS_BUILD \
  --gmp-include PATH_TO_GMP_HEADERS \
  --gmp-library PATH_TO_GMP_LIBRARY \
  --output-dir NEW_IMMUTABLE_BUILD
```

The builder verifies the source manifest, pinned native-build evidence,
native object hashes, checked archive/source-copy hashes and production
certificate limit. It records compiler and dependency identities and refuses
to overwrite a different existing build. The tensor binary references a
checked-Bliss-only symbol, so accidentally linking the original archive fails.

`verification/length30_31/audit.json` records byte-identical raw output for all
86 required low-length levels, all 20 old candidate tensor results, 18 real
nonunit length-31 candidates across five check spaces, and 32 bases of the
real length-30/q14 fixture. `fallback-smoke.json` checks an adversarial q14
fixed-cap failure in two bases without constructing its full graph, and
checks the fallback line path on a small q7 example.

The independently completed Engaging q14 full-line benchmark is stored in
`verification/canonical_scaling/q14/engaging-32349903/`: two bases agree,
1,089.41 seconds, 37.03 GiB peak RSS, and a checked certificate peak below the
limit. The small graph uses only 1,305 vertices for that same witness. This
does not bound resource usage for every q14 tensor; the full fallback can
still be expensive or reject an unrepresentable certificate explicitly.

The scope/type proof and graph-equivalence proof are in
`verification/length30_31/SCOPE.md` and
`verification/spanning_tensor_independent/AUDIT.md` respectively.
