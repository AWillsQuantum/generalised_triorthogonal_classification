# Isolated marked-code weight-layer experiment

This directory is an experimental fork. No frozen source, snapshot, cache or
production worker is modified. `prepare.py` records the original source hashes
and generates a new `d2_layers` namespace. `build.py` reuses the compiler and
native dependencies recorded in the existing local staged-worker build manifest.
It currently assumes those local dependency paths still exist.

For a marked binary code H ⊆ R, select every positive-weight H codeword up to the
first whole weight layer whose accumulated span is H. Independently select every
positive-weight R codeword up to the first whole layer spanning R. Form the union,
using one vertex per selected codeword, colored by H membership, alongside a
separate color for physical coordinates. Join each word to its support.

Complete weight layers are invariant under coordinate permutations. Thus every
marked-code isomorphism gives a graph isomorphism. Conversely the selected H
words span H and the selected union spans R, so every graph isomorphism induces a
marked-code isomorphism. A word vertex has a unique coordinate neighborhood, so
there is no additional kernel acting only on word vertices. Exact automorphism
orders, including repeated-coordinate permutations, are preserved. Empty H or R
and H=R require no special noncanonical choice. The zero word can be omitted.

Canonical coordinate order followed by RREF serialization of the entire H and R
remains an exact canonical key. Its bytes usually differ from the full-word graph;
it must be given a separate cache/snapshot identity. It can change representative
matrices and augmentation order. The output tensor key algorithms are untouched:
lexicographic through intrinsic dimension six, original pairing graph through
eleven, and line graph thereafter. This optimization is only for marked-code
canonicalization during enumeration.

Validation:

- `audit-canonical.json`: exhaustive flags H⊆R through ambient dimension four,
  plus 180 larger random flags, with coordinate permutations; exact group orders
  and bidirectional correspondence of full-graph/reduced-graph keys.
- `audit-prefix.json`: all 35 levels/247 orbit classes in the previous eight-source
  prefix audit, including threaded augmentation, empty levels and group orders
  exceeding 64 bits. Reduced representatives are recanonicalized using the old
  full-word graph before comparing exact orbit weights.
- `regression-through16.json`: every check domain through length sixteen, including
  the first provably empty dimension; downstream tensor outputs and exact widths.
- `benchmark.json`: local single-thread raw-enumeration timings for unit checks.
  Timeouts are explicitly marked and are not completeness evidence.
- `benchmark-verification.json`: complete candidate orbits recanonicalized by the
  old graph, comparing n, r, k, intrinsic dimension, distance, error coefficient,
  and orbit weight. A previously verified complete n24 raw ledger is used when
  the timed full-word run times out; its input hash is recorded separately.

Typical local commands:

```sh
python3 distance_two_classification/baseline/marked_layers/prepare.py
python3 distance_two_classification/baseline/marked_layers/build.py
export DYLD_LIBRARY_PATH=/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs
./distance_two_classification/baseline/marked_layers/audit-layers canonical
./distance_two_classification/baseline/marked_layers/audit-layers prefix
python3 -B distance_two_classification/baseline/marked_layers/regression_small.py
python3 -B distance_two_classification/baseline/marked_layers/benchmark.py
python3 -B distance_two_classification/baseline/marked_layers/verify_benchmarks.py
```

The prototype still enumerates every R codeword to find the invariant weight
thresholds. It reduces Bliss graph construction/search, not that exponential
step, parent invariants, or storage of retained isotropic prefixes. End-to-end
speedups may therefore be smaller than individual graph-canonicalization gains.

Measured results (local single-thread raw enumeration):

| Case | Original full-word graph | Weight layers | Scientific comparison |
| --- | ---: | ---: | --- |
| n22, unit check, through q10 | 8.28 s wall / 8.27 s CPU | 5.20 s wall / 4.88 s CPU | All 125 candidate orbits and 10 censuses agree |
| n24, unit check, through q11 | Exceeded the 120 s benchmark limit | 90.98 s wall / 90.84 s CPU | All 1,357 candidate orbits and 11 censuses agree with the earlier complete original ledger |

These are exploratory timings, not repeated isolated-node estimates. Other small
local audit/compilation processes ran during the experiment. The n24 result is a
lower-bound improvement comparison; no exact original completion time is claimed.
On the actual n28/q13 selfdual fixture, the selected graph has 46 codeword vertices
instead of 16,384 and preserves exact group order 768 (`actual-n28-witness.json`).

The independent mathematical review also checks 519 certified frontier flags and
519 transformed flags, including logical/check basis changes and adding checks to
logical rows. See `../../verification/marked_layers/` for the independent audit.
