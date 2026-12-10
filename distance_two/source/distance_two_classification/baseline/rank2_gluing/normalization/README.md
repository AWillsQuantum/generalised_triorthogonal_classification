# Rank-two length-30 output and Pareto pipeline

This module classifies the nonalternating output tensors in the complete
projective rank-two raw domain. The target is exact distance two, output
equivalence under CNOT and S, and costs `(input T count, N, w)`. The final
publisher separately accounts for the alternating and projectively empty
check domains. A rank-two publication does not certify other check ranks or
contiguous completion through length 30.

The authoritative maximal-parent domain is
`data/rank2-maximal-seeds30.json`. It binds all 755 maximal flags in 18 common
bilinear-rank strata, their complete block catalogues and gluing masses, the
two original rank-two task lanes, and their independently verified task
selection. `baseline/rank2_gluing/descend_union.py` injects each maximal
stratum at its own logical dimension, retains every projective nonalternating
intermediate, and deduplicates exact marked keys after a gap-free union of
parent ranges. Alternating children cannot produce nonalternating descendants.

For reproduction, use the Python environment documented in the top-level
`REPRODUCE.md`. Native builds require C++17/20 as specified by their builders,
the pinned upstream native objects, Bliss, and GMP. The original descent
release is `staging/rank2-union30-86eabc3544f2635a`; its `launch.sbatch` contains
the portable build and execution commands. The producer's build receipts
pin sources, native objects, actual headers and libraries, and the compiled
binary. Use a new output directory when changing any scientific identity.

1. Replay each raw H with
   `verification/rank2_gluing/audit_union.py RAW AUDIT.json --domain-sha256 PIN`.
   This verifies every parent range, child-key union, exact weight/incidence,
   maximal injection, physical matrix and raw-file hash. A partial upper
   chain is explicitly permitted for early processing; it is insufficient
   for the final publication.
2. Run `prepare.py --audit AUDIT.json --raw-folder RAW` for each admitted H.
   Multiple pairs can be supplied. `--maximum-k 8` is used for the final
   disjoint lower cohort; its existing upper cohort contains k9 through k12.
   The immutable input manifest records complete levels, including empty
   levels, and bounded round-robin input files.
3. `cluster/launch_rank2_normalization.py INPUT --input-sha256 PIN` stages the
   pinned original cap-1024 normalizer and submits recorded finite jobs.
   `stream_batch.py` publishes complete chunks atomically, checks every
   basis map, and resumes using exact input/source/binary identities. Resource
   deadlines can change without changing scientific identity; changing chunk
   size requires a separate cache namespace. The recovery wrapper gives
   slow native batches 900 seconds while preserving earlier chunks.
4. Run `collect.py INPUT NEW_AUDIT --input-sha256 PIN --source SNAPSHOT
   --source-sha256 PIN --results RESULT_DIRS --builds BUILD_RECEIPTS`.
   Add `--allow-partial` only for an explicitly partial intermediate. The
   collector reconstructs every input file from the full original raw level,
   checks checkpoint chains, independently replays physical tensors and
   quotient bases in native code, and stores an indexed SQLite database.
   Unsupported normalizer branches remain unresolved.
5. `cluster/launch_rank2_fallbacks.py --audit AUDIT --audit-sha256 PIN` runs
   finite original-GQ11 canonicalization on unresolved inputs. Completed
   anchors have explicit physical basis witnesses. `audit_fallbacks.py`
   independently checks actual binaries, build/source maps, original input
   matrices, output words and every basis. These are original global graph
   IDs, not finite-sector names. All dimensions at most ten are automatically
   inside the cap-1024 branch.
6. `prior_aliases.py` and `verification/rank2_gluing/audit_aliases.py` preserve
   every relevant original covered n30 ID and replay its map to the bounded
   normal form. Earlier named outputs are matched using the pinned original
   dictionary. A zero diagonal and nonzero bilinear form distinguish this
   sector from alternating and nonzero-diagonal tensors.
7. `frontier_v2.py` consumes disjoint, externally pinned level cohorts and
   independent alias/fallback admissions. It first minimizes physical k for
   each output and then computes exact width using `WIDTH_THEOREM.md`.
   Every chosen ordering has a literal schedule. It refuses a complete claim
   unless all eleven H and every k4 through k12 are covered with no missing
   parts or unresolved outputs. `verification/rank2_gluing/audit_frontier.py`
   independently replays matrices, tensors, schedules and minima, including
   every same-k witness when the width exceeds its universal lower bound.
8. `publish30.py` requires the complete frontier, its pinned independent audit,
   and full k4 through k13 raw-chain audits. It verifies the exact 153-task
   partition, preserves all 99 previously certified intrinsic-12 IDs, and
   writes JSON/gzip, CSV/gzip and a separate certification. The tables are
   exact minima within the n30 nonalternating rank-two sector; cross-rank and
   shorter-length merging remains a separate operation.

All local sources, immutable raw shards, caches and certificates live under
`distance_two_classification`. On clusters, retain source/environment/logs in
the task home and bulk input/results/builds in the task scratch directory.
Every submission uses an explicit task `--chdir` and the locked recorded-job
launcher. Original graph fallbacks reserve at least 12 GiB per concurrent
q11 worker; normalization and raw augmentation have separate resource limits.
The campaign preserves the 7,500 Perlmutter node-hour ceiling. A terminated
job or successful partial prefix is never interpreted as full task coverage.
