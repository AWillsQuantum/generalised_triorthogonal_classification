# Distributed upward enumeration of unit-check spaces

This campaign continues the reviewed `unit_shards` experiment using complete parent ledgers. All isotropic parent orbits are retained, including nonprojective spaces and zero output tensors. It is complementary to the original single-node length-28 worker and any top-down enumeration of maximal self-dual spaces; it does not modify either.

The frozen initial producer snapshot is `unit-distributed-c151e6a449572a65`. Its C++ changes only the full seed export's thread count, using the already reviewed threaded marked-layer enumerator. Range augmentation, canonical-parent filtering, exact marked-code keys, GMP automorphism orders and earliest `(global parent, extension)` selection are unchanged. Full n26 q4 seed ledgers are byte-identical at one and four threads.

`indexed.py` verifies an entire completed ledger once, checks its exact unit-check symplectic weighted count, and writes contiguous globally numbered segments. Each segment, the full parent ledger and the original parent receipt are hash-bound. The batch driver generates segment IDs only from the explicit nonnegative index range and partitions them by `segment_id % shard_count`. Each native process reads just its assigned segment. The complete merger still requires exact, gap-free parent coverage, identical binary hashes and exact key deduplication. The importer independently replays the segmented chain and rejects negative or inconsistent IDs.

One immutable Linux binary is used on both clusters: SHA256 `a3017d06a90d6e53ac746b2453ad332a9e8405d889f39d806e03dbc60f502103`. It was built on Engaging and explicitly passed a dependency/runtime smoke test on Perlmutter, including the GMP library hash. This preserves the existing strict cross-shard worker identity rather than weakening it to accommodate different builds. See `portable-smoke.json`.

## Artifacts and processing

The isolated campaign is `unit28-distributed-unit-distributed-c151e6a449572a65` beneath the existing task-specific scratch directory on each cluster. Sources, job registration and logs remain under the task-specific home directory. Its subdirectories are:

- `ledgers/`: complete isotropic orbit ledgers and receipts;
- `indexes/`: complete hash-bound parent segment indexes;
- `shards/`: independent child range outputs, receipts and logs;
- `materialized/`: raw projective nonzero candidate streams and full censuses;
- `raw-cache/`: populated only by the independently reviewed importer.

`finalize.py` rechecks the complete range union, invokes the original exact merger and materializer, checks the symplectic census, and indexes the next complete level. Its report is operational evidence, not a substitute for the recursive scientific import audit. Follow `IMPORT.md` to publish ordinary staged raw receipts. The imported campaign is processing-only: its native worker does not implement the old staged prefix-generator CLI.

The original full-ledger and shard receipts are immutable. After moving artifacts, pass explicit path maps to the importer; do not edit stored paths or receipt bytes. Existing completed protocol receipts from the original campaign remain the chosen results unless a separate full flagged-orbit comparison establishes equivalence and selection. Changing physical representatives is not permission to overwrite an existing result.

## Local verification

`local-control/` contains:

- n26 q4: all 1,114 parents, equal at one and four export threads;
- n26 q5: 18 indexed ranges produce all 6,923 child orbits, matching the reference census;
- n26 q6: 28 ranges produce all 37,455 child orbits and nine nonzero projective candidates, with exact full/projective/nonzero weighted census equality;
- `finalizer-control/`: complete merge/materialization/resume smoke check.

The separate importer tests also verify full original marked-code orbit keys, all nine legacy tensor IDs and exact N/w values, independent canonical-anchor and width recomputation, relocation, tampering, resume and file-descriptor limits. Its frozen source and audit files are listed in `import-release.json`.

## Production jobs and finite budgets

All jobs use `cluster/submit_recorded.py`, which records each Slurm ID before further submission. The authoritative machine-readable records are `seed-registration.json`, `q6-registration.json`, `q7-registration.json`, and the central task registry. These record immutable source hashes, full commands, campaign paths, range partitions and time limits.

The initial n28 q5 parent export completed on Engaging as job 32355114 in 50.1 seconds of native elapsed time, yielding 20,749 full parents and 82 segments. An unused queued duplicate, 32355326, was retired after the seed completed. The separate Perlmutter n26 control is job 62910840.

The n28 q6 pilot assigns even segments to Engaging 32355723 and odd segments to Perlmutter 62910908. While the latter remains queued, Engaging fallback 32355997 computes only the missing odd ranges in its separate cluster filesystem. A finished duplicate is independently compared; it is not counted twice. The even half completed in 37 seconds wall / 248.8 seconds CPU with eight allocated CPUs (about 84% utilization), and reported peak RSS of 89,276 KiB. The native statistics identify extension-orbit work and hyperplane filtering as the dominant costs; parent reconstruction is small.

The q6 union/materialization/index job is 32356344. Four q7 range jobs, 32356345, 32356347, 32356352 and 32356354, depend on successful union completion. Each reserves eight CPUs, 32 GiB and 30 minutes, with eight direct native range workers. The expected q7 input is the full q6 ledger of 224,236 parents, segmented in blocks of 512 (438 ranges). The importer raises the soft descriptor limit within the existing hard limit when validating these streams.

Perlmutter allocation usage remains recorded with the main campaign and subject to its 7,500 node-hour ceiling. These pilots reserve minutes, not open-ended resources. Queued or partially completed levels are never reported as complete classifications. No q12/q13 upward production was requested; the present focus is q6–q8.
