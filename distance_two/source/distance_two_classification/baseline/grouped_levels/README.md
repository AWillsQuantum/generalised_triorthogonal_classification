# Compact grouped processing of complete raw levels

This is a separate consumer for the immutable staged raw campaigns. It never runs raw enumeration or edits the raw cache. It reads a complete `qNN.jsonl` plus its matching receipt, proves explicit quotient-basis equalities, computes the existing tensor key for one anchor per proven group, and independently computes every physical protocol's exact compressed width. The full isotropic census and all physical witnesses are retained. Tensor schemes remain lexicographic through intrinsic dimension 6, pairing-product-graph-v1 through 11, and line-product-graph-v2 through 13. This release rejects larger task dimensions.

A grouping key is only a reuse hint. Every physical witness carries an explicit basis of its intrinsic tensor quotient, and Python independently re-evaluates every coefficient in that basis before the anchor is reused. The native small-spanning graph may split equivalent outputs; this only costs extra anchors and cannot merge unequal outputs. Anchor canonicalization uses the campaign's original tensor worker. The original enumeration worker is read only to verify its SHA256 against each raw receipt.

## Files and resume

For each task, `grouped-levels/task-INDEX-INPUTHASH/` contains a lock, input identity, progress, proof JSON and a durable SQLite database. Group records, anchor results and exact-width results are independently committed and hash-bound. Interrupted groups or anchors are retried; committed ones are replayed. Width commits occur every 32 cheap results or after one second, so only the last small uncommitted batch can be lost. Source/binary/input changes create a separate checkpoint identity.

A completed task publishes one deterministic `grouped-evidence/task-INDEX-INPUTHASH.zip` and the ordinary `task-INDEX-orbits.json`. The archive contains the grouping bases, legacy anchor results/build evidence, every width schedule, and an input/member-hash manifest. File count is bounded per level, independent of candidate count. Keep the raw ledger, archive and final receipt together; the SQLite checkpoint can be retained for replay/resume. No per-candidate scratch files are created.

Existing compact receipts are checked against their complete archive before being preserved byte-for-byte. Existing original staged receipts are reassembled from their original bound canonical/width caches using the unchanged staged assembler, with exact equality required. Other old proof formats are rejected without changing the file; exclude independently verified legacy tasks from the selected task set. Never silently replace completed physical representatives from another raw campaign.

`verify.py DOMAIN CAMPAIGN --task INDEX` independently replays the archive against the original raw ledger and final receipt. Add `--recompute-width` to rerun every exact width search and `--tensor ORIGINAL_BINARY` to recompute every anchor. Neither option rewrites evidence.

## Portable build

The cluster source snapshot must include the files in `source-manifest.json`, with the standard `code -> ../code` and `research -> ../research` links to the pinned upstream trees. The grouped processor may use a different snapshot from the original raw campaign. The original campaign's domain bytes and original raw/tensor binary hashes must match.

Build the checked Bliss library with the reviewed `verification/canonical_scaling/q14/build_checked.py --library-only` helper, then:

```sh
python -B distance_two_classification/baseline/grouped_levels/build.py \
  --native PINNED_CODE/code/native --native-build PINNED_NATIVE_OBJECTS \
  --checked-bliss-build CHECKED_BLISS --helpers-root SNAPSHOT/distance_two_classification/verification/spanning_tensor \
  --gmp-include GMP_INCLUDE --gmp-library GMP_LIBRARY --output NEW_BUILD/group-worker
```

The builder checks the pinned native verification record against all linked sources, headers and vendor archive; verifies checked Bliss's full guard setting, copied sources and archive hash; and binds native objects, compiler, command and GMP evidence. Existing unequal builds are rejected.

## Driver and progressively published levels

```sh
python -B distance_two_classification/baseline/grouped_levels/driver.py DOMAIN CAMPAIGN \
  --raw-worker ORIGINAL_RAW --tensor ORIGINAL_TENSOR --group-worker NEW_GROUPER \
  --helpers-root SNAPSHOT/distance_two_classification/verification/spanning_tensor \
  --selection BOUND_TASK_SELECTION --shards 4 --shard-index 0 \
  --cpus 32 --memory-gib 96 --level-workers 16 --group-workers 1 --tensor-workers 1 \
  --seconds 14400 --level-seconds 10800 --operation-seconds 7200 --watch
```

A selection uses the existing `manifest_sha256`, `selected_count`, `task_indices` schema. Without a selection or task filter, the driver discovers all available complete raw tasks; it explicitly does not assert completion of the whole domain. A task is assigned by `task_index % shards`, independent of which levels happened to be ready. `--watch` scans for newly published complete receipts every 30 seconds. It is safe to rerun after a bounded job ends. Unpublished levels, resource deferrals, busy locks, failures and timeouts never become complete task receipts.

The driver reserves one coordinating CPU plus the maximum simultaneous native phase workers per level. Memory reservation per level is one GiB for Python/ledger data plus the maximum of two GiB per grouping worker and tensor-worker reservations (q<=9:1, q10:2, q11:6, q12:12, q13:24 GiB). Exact widths are serial within a level and included in this phase maximum. These are conservative scheduling estimates, not proofs of peak RSS. Slurm's node allocation is the hard aggregate RAM limit. Tasks that cannot fit the requested budget are deferred. Timeouts kill process groups and publish no incomplete scientific result. The outer shutdown waits for the inner cleanup before its final kill, avoiding nested process-group cleanup races.

For raw campaigns with high task counts, start with 32 CPUs and 96 GiB per node, 1 grouping and 1 tensor worker per level. This admits many low-dimension levels and automatically reduces concurrent high-dimension work. More nodes are added with immutable task shards, not by increasing the node's level count without its RAM allocation. The raw enumeration job's CPU/RAM use is independent of this consumer.

## Slurm wrapper

`cluster.sbatch` is portable to Engaging and Perlmutter. It builds only the new grouper in an isolated `build/grouped-SNAPSHOT` directory under a lock. Raw/tensor binaries stay in their original build directory. Arguments, in order:

```
CLUSTER GROUPED_SNAPSHOT ORIGINAL_SNAPSHOT ORIGINAL_BUILD PROFILE CAMPAIGN
SELECTION SHARDS CPUS MEMORY_GIB LEVEL_WORKERS GROUP_WORKERS TENSOR_WORKERS
RUN_SECONDS LEVEL_SECONDS OPERATION_SECONDS [RAW_NAME] [TENSOR_NAME] [WATCH]
```

Profiles are `25-26`, `27-28`, `29`. `SELECTION` is `available`, `survivors`, or an absolute path to a bound task subset. `WATCH` is `yes` or `no`. Array index comes from `SLURM_ARRAY_TASK_ID`. The wrapper verifies requested CPU/RAM against the allocation, uses `$HOME/distance_two_classification` for sources/environment, Engaging's task-specific scratch or Perlmutter's `$SCRATCH/distance_two_classification` for builds/results, and keeps new run logs inside the explicit campaign's `grouped-runs/` directory.

Example command body for a four-node array (root supplies the usual cluster account/partition and separate Slurm output path):

```sh
sbatch --array=0-3 --cpus-per-task=32 --mem=96G --time=04:10:00 \
  cluster.sbatch engaging GROUPED_SNAPSHOT ORIGINAL_SNAPSHOT ORIGINAL_BUILD \
  27-28 EXISTING_RAW_CAMPAIGN available 4 32 96 16 1 1 14400 10800 7200 \
  raw-worker-layers tensor-worker-q13 yes
```

For Perlmutter replace `engaging` with `perlmutter` and supply its allocation/account/QoS flags. Source/build/campaign names are explicit, so separately redistributed raw campaigns are processed independently. Nothing here submits jobs automatically.

## Verification

`test_regression.py` reproduces all 86 small completed tasks (20 candidates, including ten nonunit candidate-bearing tasks), exact complete scientific dictionaries, every anchor, and every exact width. Its `--q8` mode processes the real unit26 q8 marked-layer ledger and compares all 7,709 marked-code orbit keys, orbit weights, canonical output IDs and physical costs against the already completed old campaign, allowing only different physical representatives and schedules. The pilot used 30 anchors, approximately 44 seconds locally, and a 1.3 MB final evidence archive.

`test_faults.py` covers operation timeout, level timeout, parent-only SIGTERM at both levels of the process tree, a resistant grandchild, committed SQLite resume, deterministic archive/receipt regeneration, preservation of completed receipts, corrupted-archive/receipt rejection, and immutable two-shard scheduling with four worker slots but one memory slot. The final regression artifacts and independent review are bound in the release manifest.
