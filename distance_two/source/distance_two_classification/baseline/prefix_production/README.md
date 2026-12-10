# Shared-prefix task adapter

`run_prefix.py` runs one fixed check space through its largest selected logical dimension. The native command is `prefix-worker-exact n maximum_q check_rows...`. The adapter caches every completed logical level, then imports the unchanged baseline width and matrix-check functions to produce ordinary `d2-logical-task-result-v1` receipts. The existing merger reads those receipts without treating the shared-prefix execution as an ordinary single-q command.

`batch_prefix.py` runs independent check spaces concurrently. Example from the workspace or staged snapshot root:

```sh
python -B distance_two_classification/baseline/prefix_production/batch_prefix.py \
  distance_two_classification/data/tasks25-26.json RESULTS \
  --worker PREFIX_WORKER \
  --selection distance_two_classification/analysis/logical-survivors25-26.json \
  --pruning-certificates distance_two_classification/analysis/logical-pruning25-26.json \
  --workers 16 --augmentation-threads 1 \
  --native-seconds 7200 --group-seconds 14400
```

`--workers` is the number of simultaneous check spaces. `--augmentation-threads` sets `D2_PREFIX_THREADS` for each native worker; allocate at least their product in CPU cores. It is recorded in execution metadata. Use one thread for broad batches unless native thread scaling has been measured. Set the GMP runtime library path as for the exact native worker.

The 25–26 selection contains 1,182 tasks in 199 check spaces. At length 25 the 100 tasks occupy 25 check spaces and have quotient dimension at most 11. At length 26 the 1,082 tasks occupy 174 check spaces and reach quotient dimension 24 and logical dimension 12. The sole q12 task has original index 303. The existing q12 tensor-graph benchmark reached approximately 7.04 GiB RSS; this is a specific benchmark, not a full-task memory ceiling. Run this check-space group with ample memory and reduced concurrency. The summary `analysis/logical-pruning25-26-summary.json` lists every selected group, its maximum q and its quotient dimension.

Scheduling flags `--minimum-length`, `--maximum-length`, `--minimum-quotient-dimension` and `--maximum-quotient-dimension` select a subset of groups. Either nondefault quotient bound requires the hash-bound pruning certificate. For example, use maximum 18 for a broad batch and minimum 19 for a separate batch with more memory and native threads per check space. These flags defer tasks; they do not certify those tasks absent. Each batch records both quotient bounds and its exact group/task selection. All original task indices remain unchanged.

With `--phase native`, only native caches are produced. With `--phase width`, only available caches receive exact-width processing. The default `--phase all` does both. Width processing can use lower levels completed before a native timeout. A batch or group is unsuccessful until all its selected tasks have the requested phase complete; the complete lower-level evidence is retained.

Every cache receipt binds the original manifest hash, check-space ID and rows, n, r, q, native executable hash and raw-output hash. The maximum requested q is an execution property and does not enter the level identity. A later higher-q run can reuse earlier levels. Native augmentation currently restarts from dimension zero after interruption; replayed complete levels must match their original JSONL bytes before reuse. Native checkpointing of orbit-level state is not implemented.

An output level is published only after its terminating census validates candidate counts and exact orbit-size sums. Incomplete levels remain `.partial-*` files and never supply completion evidence. Execution manifests record failures and timeouts separately. Batch timeouts kill the runner and its native process group. A per-check-space lock prevents two writers from sharing a cache. Width work has per-candidate progress checkpoints, and the final receipt binds both the native level and width source hashes.

The regression `test_cache.py` checks interrupted-level publication, byte-preserving replay when q increases, digest tampering rejection, and a real native n8 example passed through exact width and the existing merger. Run it with `--worker PREFIX_WORKER --output RECEIPT.json`. It creates disposable, explicitly synthetic interruption fixtures; the real scientific witness is the n8 CCZ protocol with costs (n,N,w)=(8,4,4).
