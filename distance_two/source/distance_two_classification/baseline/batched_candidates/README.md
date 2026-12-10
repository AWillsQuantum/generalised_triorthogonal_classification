# Portable batched candidate processing

This adapter imports the original frozen `candidate.compute` and
`pipeline.assemble`. It does not change scientific code, raw enumeration,
per-candidate cache identities, tensor key schemes or ordinary task receipts.

Each shard validates a complete raw level once. It writes hash-bound chunk
payloads containing the original raw records and original level receipt; a chunk
process reads only its small payload and computes its candidates sequentially.
The original full ledger is checked again during ordinary task assembly. Thus
there is no per-candidate full-ledger parse. Completed candidate caches remain
independently resumable and compatible with the existing pipeline.

Shards assign candidate i by i modulo shard count, independently in every task.
All shards must use the same count. Candidate cache locks tolerate duplicate
invocations; use separate logs and the same original campaign. A shard's success
does not assert whole-task completion. The last process-phase shard normally
assembles the task; a later `--phase assemble` is also supported.

`--workers` bounds total live chunks; canonical and width caps additionally bound
each kind. The shared memory reservation budget uses the existing conservative
tensor-dimension table plus one GiB Python overhead per chunk by default. Width
chunks reserve two GiB including that overhead. These are scheduling reservations;
Slurm's job allocation provides the hard physical memory limit. Set the driver
budget below the allocated node memory. Each candidate, each chunk, and the whole
invocation have independent wall-time bounds. Chunk process groups and all their
descendants are killed on timeout or preemption; completed caches survive.

Use the **original cluster raw and tensor binaries**, and the original snapshot's
staged Python directory. The raw worker digest must match the cached level receipt.
This processor never executes the raw worker. A new processor snapshot need only
contain `run.py`, `chunk.py`, `common.py`, `cluster.sbatch` and its source manifest.
No native build is required.

Direct CLI example (illustrative; no submission is performed here):

```sh
python -B BATCH_SNAPSHOT/run.py DOMAIN.json ORIGINAL_CAMPAIGN \
  --staged-root ORIGINAL_SNAPSHOT/distance_two_classification/baseline/staged_production \
  --raw-worker ORIGINAL_BUILD/raw-worker-layers \
  --tensor-worker ORIGINAL_BUILD/tensor-worker-q13 \
  --task-index TASK --phase process --shards 4 --shard-index 0 \
  --workers 64 --canonical-workers 56 --width-workers 8 \
  --memory-gib 224 --chunk-size 32 \
  --candidate-seconds 1800 --chunk-seconds 3600 --seconds 6600
```

A selection file can replace or bound `--task-index`; the option can also be
repeated for multiple tasks. Missing/incomplete raw levels are explicitly reported
and produce an incomplete exit. Insufficient memory defers work without fabricating
cache or task receipts. Task/check-space consistency and exact raw identity are
validated before staging chunks.

`cluster.sbatch` supports both Engaging and Perlmutter. Submit it as a one-node
Slurm array; `SLURM_ARRAY_TASK_ID` selects the shard. Its positional arguments are:

```
cluster batch_snapshot original_snapshot original_build profile campaign phase
TASK SHARDS WORKERS CANONICAL_WORKERS WIDTH_WORKERS MEMORY_GIB
[CHUNK_SIZE=32 CANDIDATE_SECONDS=7200 CHUNK_SECONDS=14400 RUN_SECONDS=14400
 RAW_BINARY_NAME=raw-worker-layers TENSOR_BINARY_NAME=tensor-worker-q13]
```

Profiles are `25-26`, `27-28`, and `29`. `original_build` is a directory name under
the task's scratch/build directory. For example, the existing unit26 campaign uses
snapshot `layers-3710647c1f344b6b`, build `layers-layers-3710647c1f344b6b`, and campaign
`26-unit-fast-layers-3710647c1f344b6b`; tasks 298/299/300 are q7/q8/q9, and task301 is
q10. The tested grouped approach already handles q9, so this is a general fallback,
not a request to duplicate that completed work.

Resource examples: 64 allocated CPUs/256 GiB with driver memory224, workers64,
canonical56,width8; or a Perlmutter CPU node with driver memory448, workers128,
canonical112,width16. High intrinsic dimensions automatically reduce concurrency
under the reservation budget. Always set run seconds below the Slurm wall limit.

Validation:

- `regression16.json`: 86 ordinary tasks / 40 caches, identical scientific inputs,
  outputs, widths, schedules and per-candidate cache identities across two shards.
- `real-sample-regression.json`: six actual unit26 q7/q8/q9 witnesses, 12 operations,
  identical results to direct frozen computation.
- `resource-regression.json`: total CPU limit, saturated memory rescheduling, and
  insufficient-memory deferral.
- `../../verification/batching/audit.json`: independent 86-task saturated-memory
  run; candidate/chunk/global-preemption process-tree cleanup, resume, and payload,
  frozen-source and binary tamper rejection.
- `real-level-parser-benchmark.json`: actual q7=610, q8=7,709, q9=13,172 candidates.
  On this laptop the old repeated full validation costs about294 CPU seconds at q8
  and882 CPU seconds at q9; one validation per shard costs19ms and33ms respectively,
  plus linear payload creation/parsing. These are warm-cache parser measurements,
  not total scientific-runtime predictions.
