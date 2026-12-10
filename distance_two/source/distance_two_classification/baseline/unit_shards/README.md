# Distributed single-level augmentation prototype

This isolated experiment distributes a complete isotropic augmentation level by
disjoint ranges of parent orbits. It leaves the audited production workers and
their receipts unchanged. No cluster jobs were launched for this experiment.
The current CLI supports physical length at most 29 and logical dimension at
most 13. It is tested primarily on the difficult unit-check case
`H = span(11...1)`.

`worker.cpp` uses the frozen marked-layer canonicalizer. `build.py` checks the
parent source manifest, native source files, headers, native builder and Bliss
vendor archive against their recorded hashes before linking the native objects.
The build receipt also binds the objects, linked libraries and compiler.

## Ledger and coverage contract

A parent ledger contains **every** isotropic orbit at that dimension, including
nonprojective subspaces and subspaces with zero output tensor. An existing raw
candidate cache is not a sufficient parent ledger. Each ledger has consecutive
global IDs assigned in exact canonical-key order; every row records quotient
RREF rows, canonical key, automorphism order and exact orbit size.

For each assigned parent the worker reconstructs the marked-code automorphism
generators from its rows. It enumerates every stabilizer orbit of nonzero vectors
in the common-orthogonal quotient. Thus every possible child orbit has a
representative among the extensions of the complete parent domain. Removing the
hyperplane-invariant rejection adds duplicates but cannot remove children.
Exact marked-code keys remove those duplicates. The orbit weight remains
`|Aut(H)| / |Aut(H,R)|`, using exact GMP integers.

Each range shard retains the extension with minimum
`(global parent ID, extension-orbit ordinal)` for each key. The merger applies the
same rule across shards. Changing the range partition therefore preserves the
selected rows byte for byte for a fixed filter mode. Switching the filter may
select another representative of the same orbit; its key and weight agree.

The merger verifies the full parent ledger and its receipt, each shard's parent
ledger and parent-receipt hashes, exact gap-free nonoverlapping range coverage,
common worker and filter identities, sorted keys, recorded row counts and exact
orbit denominators. It does not accept a candidate-only parent set as complete.
This is a provenance chain from a reviewed full export or a previously checked
full merge, rather than a mathematical proof of arbitrary supplied JSON.

The driver publishes native stdout atomically only after successful exit and
publishes its completion receipt after validation. Interrupted work has no valid
completed receipt. A timed regular-file stdin spool prevents a child that never
reads stdin from bypassing the deadline. The reviewed staged process controller
forwards SIGTERM/SIGINT and kills resistant descendants. Completed artifacts are
immutable; use a new output path for a retry after an invalid artifact.

## Build and example

From the repository root, with paths to a verified native build and GMP:

```sh
python -B distance_two_classification/baseline/unit_shards/build.py \
  --native code/code/native --native-build /path/to/native-build \
  --gmp-include /path/to/gmp/include --gmp-library /path/to/libgmp.so \
  --cxx g++ --output /task/scratch/unit-shards/build/worker
```

The following length-16 example exports all 34 dimension-five parents, splits
them into two independent jobs, merges the dimension-six level, and emits the
usual raw-candidate/census stream. The two `shard` commands may run concurrently.
The ledger and its adjacent `.receipt.json` must both be staged to each worker.

```sh
python -B distance_two_classification/baseline/unit_shards/driver.py export \
  /task/scratch/unit-shards/n16-q5.jsonl --n 16 --q 5 --checks 65535 \
  --worker /task/scratch/unit-shards/build/worker --seconds 300
python -B distance_two_classification/baseline/unit_shards/driver.py shard \
  /task/scratch/unit-shards/n16-q5.jsonl /task/scratch/unit-shards/n16-q6-a.jsonl \
  --start 0 --stop 17 --filter on --worker /task/scratch/unit-shards/build/worker
python -B distance_two_classification/baseline/unit_shards/driver.py shard \
  /task/scratch/unit-shards/n16-q5.jsonl /task/scratch/unit-shards/n16-q6-b.jsonl \
  --start 17 --stop 34 --filter on --worker /task/scratch/unit-shards/build/worker
python -B distance_two_classification/baseline/unit_shards/driver.py merge \
  /task/scratch/unit-shards/n16-q5.jsonl /task/scratch/unit-shards/n16-q6.jsonl \
  /task/scratch/unit-shards/n16-q6-a.jsonl /task/scratch/unit-shards/n16-q6-b.jsonl
python -B distance_two_classification/baseline/unit_shards/driver.py materialize \
  /task/scratch/unit-shards/n16-q6.jsonl /task/scratch/unit-shards/n16-q6-raw.jsonl \
  --worker /task/scratch/unit-shards/build/worker
```

The merged child ledger is a complete parent ledger for the next level. A shard
is one native CPU process. Schedule many ranges with bounded concurrency, retain
all range receipts, and perform one complete merge before advancing a level.
Use the campaign's designated scratch directory for ledgers and transient data;
keep small source snapshots and registration records in its home directory.

## Validation and filter costs

`validation-v3/verification.json` binds the hardened driver and final local
build. Eleven cases cover the root, empty parent/child levels, nonprojective
parents and dimensions through ten. Each test compares the complete canonical
key/weight set and full census with the original unfiltered full enumeration,
both with and without the invariant rejection. Single-range and three-range
merges select identical origins and rows.

The earlier larger experiments use identical C++ sources and pinned native
dependencies; their Python sources are preserved in `history-v2/`. They include
length 24, dimension 9, with all 9,469 parents, 3,295 child orbits and 469 nonzero
projective orbits. `symplectic-audit.json` independently checks all recorded
unit-H census totals against the closed symplectic formula, including counts
larger than 64 bits. Its separate RREF enumeration verifies 15 small cases
without importing any production solver.

`runtime-audit-final.json` checks the bounded-stdin deadline and SIGTERM cleanup
with a resistant grandchild, and rejects overlapping/missing ranges and altered
parent provenance. Both direct native children and resistant descendants are
gone after interruption; no final output is published.

Representative single-CPU augmentation timings (sum over the three shards,
excluding full parent export and Python overhead) are:

| Length | Child dimension | Parent orbits | Filter on | Filter off |
| --- | --- | ---: | ---: | ---: |
| 20 | 9 | 83 | 0.098 s | 0.071 s |
| 22 | 10 | 187 | 0.506 s | 0.199 s |
| 24 | 9 | 9,469 | 30.47 s | 34.75 s |

Disabling the filter helps near maximal isotropic dimension in these tests, but
is slower at length 24, dimension 9. Keep the default `on`; a representative
pilot can select `off` for a complete level. The current merger requires all
shards of a level to use the same choice.

Re-run the core checks with:

```sh
python -B distance_two_classification/baseline/unit_shards/validate.py \
  --worker /path/to/worker --output /new/validation-directory \
  --cases 8:1,8:2,8:3,8:4,8:5,10:3,12:4,16:6,18:8,20:9,22:10
python -B distance_two_classification/baseline/unit_shards/audit_runtime.py \
  --output /new/runtime-audit.json
python -B distance_two_classification/baseline/unit_shards/audit_symplectic.py \
  /new/validation-directory/verification.json --output /new/symplectic-audit.json
```

## Remaining integration work

This is a validated prototype, not a replacement production receipt pipeline.
Before a cluster deployment, freeze a source snapshot and build it there, add a
reviewed importer for the materialized raw level into the staged tensor/width
cache schema, and register every job with the root campaign. The scientific
scope remains unchanged, and existing campaign completion claims do not depend
on this experiment.

Initial `export` recomputes its full parent level on one native thread. It cannot
recover missing isotropic parents from an existing candidate-only cache. Each
shard currently scans and validates the full parent ledger before spooling its
range; an indexed ledger can avoid this repeated I/O if parent files become
large. A native shard keeps its distinct children in memory, while the merger
streams one row per shard. Use modest parent ranges for large levels and measure
memory in a pilot before packing full nodes. Export and materialization are
serial in this prototype. The main campaign's 7,500 Perlmutter node-hour ceiling
continues to apply to any future deployment.
