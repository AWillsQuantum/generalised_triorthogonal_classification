# Indexed complete task domains

This isolated implementation preserves the original complete logical task domain and its global task indices while storing one SQLite record per check space H. It does not alter authoritative length-26–31 manifests, worker sources, live jobs or cutoff certificates.

`domain.sqlite` stores each complete-source check in its original order and the half-open global task range `[task_start,task_stop)`. Task k has index `task_start+k-1`; every k from 1 to `floor(n/2)-r` is present. Unsupported native dimensions remain present with `supported=false`. An H with zero tasks remains in the check table. The scientific domain digest is the SHA256 of the exact bytes that the existing `tasks_exact.py` would write, generated as a stream; the full legacy JSON need not be written or retained in RAM.

## Build and verify

Run from the repository root, with assertions enabled:

```sh
PY=/tmp/gt-coverage-venv/bin/python
D=distance_two_classification/baseline/indexed_domain
$PY -B "$D/domain.py" import distance_two_classification/baseline/tasks29.json NEW_INDEX
$PY -B "$D/domain.py" verify NEW_INDEX
$PY -B "$D/domain.py" lookup NEW_INDEX 100 --expected-domain-sha256 SCIENTIFIC_HASH --expected-index-manifest-sha256 INDEX_HASH
```

For a new complete source:

```sh
$PY -B "$D/domain.py" build COMPLETE_CHECK_SOURCE.json NEW_INDEX --minimum-length 32 --maximum-length 32 --supported-logical-dimension 14
```

Only a complete independently audited check domain is suitable as `COMPLETE_CHECK_SOURCE.json`. `append_complete.py` performs a streaming append of one complete audited length to the prior immutable complete domain. It reproduced the existing through-31 file byte for byte in the replay.

The index manifest binds its database, complete source and generated scientific domain. A production snapshot must pin **both the index manifest and database**. `Domain(..., expected_index_manifest_sha256=...)` enforces the pinned manifest, then checks its database digest. Without an external manifest pin, opening an index checks local integrity only; `Domain.verify()` additionally reconstructs all task ranges, auxiliary SQL columns and exact legacy hash. Neither a locally rewritten claimed digest nor a bound task packet alone supplies an external trust anchor.

Python readers use `Domain.lookup(global_index)`, `Domain.tasks(first,stop)`, `Domain.checks(length,first,stop)` and `Domain.packet(global_index)`. Task ranges are half-open. `checks` indices are global H ordinals when `length=None`, and length-local H ordinals otherwise. `packet` is a small explicit task binding for a derivative worker; frozen workers continue to use their original manifests.

## Independent proof chunks and selection

```sh
$PY -B "$D/proofs.py" generate NEW_INDEX PROOF_CHUNKS --length 32 --workers 32 --chunk-size 128 --first-chunk 0 --stop-chunk 100
$PY -B "$D/proofs.py" assemble NEW_INDEX NEW_PROOF_INDEX PROOF_CHUNKS MORE_CHUNKS
```

Generation holds at most twice the worker count of pending chunks. It calls the existing independently reviewed `analyse`, `verify_analysis`, and independent reason checker. Chunk numbering is length-local and compatible with prior proof chunks. Assembly accepts only complete gap-free coverage, binds source/generator/verifier hashes, and independently verifies every H analysis and every retained k before publishing. Existing length-30 proof chunks can be reused unchanged.

`Proofs(...).retained(first,stop)` streams retained **global** task indices. The proof database stores a retained-k bitmask and proof analysis per H, not millions of per-task Python records. `Proofs.reason(index)` returns the original precise reason list. A no-projective or zero-output certificate does not imply a zero raw isotropic-subspace census.

## Coverage and Pareto merge

```sh
$PY -B "$D/coverage.py" NEW_INDEX NEW_PROOF_INDEX NEW_MERGE CAMPAIGN_A CAMPAIGN_B --expected-index-manifest-sha256 INDEX_HASH --expected-proof-manifest-sha256 PROOF_HASH
```

The two required manifest pins must come from the trusted verified publication/snapshot. Recomputing them from an untrusted replacement is not verification.

Optional `--baseline BASELINE --baseline-certification CERTIFICATE` requires the prior certified cutoff immediately before the indexed interval. Immediate `task-*-orbits.json` children of each campaign are read as streams. Actual receipts are checked against exact task lookup, census identities, candidate counts and exact integer weights. Conflicting replicas or nonzero outputs contradicting exclusions fail. Candidate ordering is resolved by original global task index then native candidate order, independent of file discovery order.

`merge.sqlite` records actual receipts and performs Pareto dominance on all three costs `(n,N,w)` separately for each intrinsic output ID. `protocols.jsonl` contains the frontier in the usual sorted order. `coverage.json` reports actual versus proved coverage separately. Missing task indices are streamed to `missing-task-indices.jsonl`. Unsupported retained dimensions therefore remain visible as missing work. An interval-complete merge does not imply a continuous cutoff without a preceding certified baseline. The new schema is `d2-indexed-task-frontier-v1`; adapt a future consumer explicitly rather than treating it as an old JSON table.

This is a merge and coverage interface, not a replacement for independent witness, tensor-equivalence, or optimum-width certification. Surviving physical matrices are checked during merge; the original independent certification audits remain required before claiming a new classified cutoff.

## Scale and provenance

The length-29 replay agrees on every task and all 141 interval Pareto rows. Length 30 contains 131,602 H and 1,164,309 tasks: its legacy JSON is 368,089,377 bytes, whereas the H index is about 29 MiB and proof index about 57 MiB. The independent parser/range test and complete per-task comparison are under `verification/indexed_domain/`. The proof importer used roughly 57 MB RSS in the observed length-30 run. These measurements concern host-side domain/proof handling; they do not bound the native orbit or tensor workers' memory.

The streaming parser limits a single scalar/nested JSON value to 8 MiB; top-level arrays are streamed. It rejects malformed/truncated JSON, nonfinite numbers and duplicate top-level keys. SQLite uses an 8 MiB page cache and disk-backed temporary storage. The check-sweep auditor still retains each rank's canonical-code set; it avoids the entire multi-million-entry check-domain Python object but is a separate memory cost from task indexing.
