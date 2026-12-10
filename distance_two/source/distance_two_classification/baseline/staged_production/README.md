# Independent raw, tensor and width stages

`pipeline.py` caches complete raw logical levels, processes tensor canonicalization and width independently for each candidate, and assembles the original task-result schema in native candidate order. Frozen `prefix_production/` sources are unchanged.

Example arguments, run from the staged source root:

```sh
python -B distance_two_classification/baseline/staged_production/pipeline.py \
  DOMAIN OUTPUT --selection SELECTION --pruning-certificates CERTIFICATES \
  --raw-worker RAW_PREFIX_WORKER --tensor-worker TENSOR_WORKER \
  --phase raw --raw-workers 8 --augmentation-threads 1 --raw-seconds 7200

python -B distance_two_classification/baseline/staged_production/pipeline.py \
  DOMAIN OUTPUT --selection SELECTION --pruning-certificates CERTIFICATES \
  --raw-worker RAW_PREFIX_WORKER --tensor-worker TENSOR_WORKER \
  --phase process --canonical-workers 8 --width-workers 4 \
  --memory-gib 64 --candidate-seconds 3600
```

The phase choices are `raw`, `canonical`, `width`, `process` (canonical and width concurrently, then assembly), `assemble`, and `all`. A process pass can run while an independent raw pass is still working: it reads only atomically completed levels. Repeat the process pass as more levels complete. Prefer separate raw/process invocations in production; `all` waits for every selected raw group before processing and one difficult group can delay its completed peers.

Selection uses original task indices and bound domain/certificate hashes. Minimum and maximum length or quotient-dimension flags can select disjoint scheduling tranches. These flags defer tasks and never certify them absent. `pipeline-runs/` records each exact invocation and its completion or unresolved outcomes. Missing levels or interrupted candidate work keep that invocation incomplete while preserving successful caches.

Raw augmentation uses `raw-workers × augmentation-threads` CPU threads. Canonical and width workers are independent settings. Tensor workers reserve memory from a shared budget for this invocation:

| Intrinsic dimension | Reserved GiB per tensor worker |
|---:|---:|
| 1–9 | 1 |
| 10 | 2 |
| 11 | 6 |
| 12 | 12 |
| 13 | 24 |

A candidate whose reservation exceeds the configured budget is explicitly deferred. The scheduler never launches it merely because a CPU is free. The memory budget covers tensor reservations; the node allocation must also leave headroom for Python, width workers and any raw augmentation run on the same node. Budgets are per invocation, so separate pipelines sharing a node must have disjoint memory allocations. The reservation values are conservative scheduling estimates, not proved worst-case memory bounds.

Completed raw levels bind the raw executable, domain, check space, logical dimension and raw-output hash. Each canonical result binds the exact raw record and full physical matrix hashes, raw-level and raw-executable hashes, tensor-executable hash and adapter-source hashes. Width caches bind the same raw evidence and exact width implementation hashes; they intentionally remain independent of the tensor executable. Final receipts bind both executable stages and every candidate-cache digest.

Per-candidate files are atomically published only after their calculation succeeds, and have per-candidate writer locks. The assembler requires every candidate in a completed level, verifies exact counts and orbit-size sums, and restores original order. It never publishes a partial task receipt. Canonical output must have the correct intrinsic dimension, dispatch scheme, coefficient-word count, zero padding and nonzero tensor. Width processing independently verifies the complete matrix, exact distance and error coefficient before optimization.

SIGTERM/SIGINT handlers stop new subprocess creation and terminate tracked raw workers and candidate process groups, including a tensor worker spawned by its Python adapter. The registry covers in-flight spawns; individual candidate timeouts also kill their whole process group. Completed peer calculations survive either form of interruption. Native augmentation itself still restarts at dimension zero and checks any complete prior levels byte-for-byte.

`regression.json` records full scientific equality with all 86 required task receipts through length 16 and selected original length-22 receipts, including complete censuses, candidate rows, output IDs, optimal widths and schedules. It also records individual tensor interruption/retry, retained peers and widths, tamper rejection and concurrent memory-reservation tests. Independent termination tests are supplied by the mathematical audit under `verification/staged/`.

Current efficiency limitation: each candidate subprocess reparses and validates its entire raw level, and hashes its implementation files. This is quadratic aggregate parsing in the number of candidates in a level. Raw JSONL sizes and `census.nonzero_representatives` provide direct profiling counters; `regression-level-profile.json` records these for current tests. A later separately reviewed adapter can publish one bound candidate task package per candidate to reduce repeated parsing, while retaining the original immutable level as the coverage ledger. This optimization does not change the current scientific scope or cache semantics.
