# Length-30 projective continuation

This directory adds an isolated campaign to the frozen length-28 projective enumerator. It does not replace any authoritative task domain or complete-H catalogue. The pinned SQL domain and proof index are `../indexed_domain/validation30` and `../indexed_domain/proofs30`.

The six published lanes cover all **7,409 retained nonunit tasks in 1,032 check spaces**, exactly once:

- `domain30/`: rank-two lanes (153 tasks), rank-three/four cluster lanes and a small laptop lane (3,403 tasks).
- `domain30-wide/laptop.json`: ranks five through eight (3,853 tasks).

`verification/indexed_domain/n30-nonunit-lanes-audit.json` independently reconstructs that union without importing the producer. Unit-check tasks remain outside this campaign. The original complete check-domain and all proof exclusions remain unchanged.

`capture.py` uses the reviewed rank-two-through-four native worker; `capture_wide.py` uses `../projective_wide/build-local/raw-projective-wide` for the remaining ranks. The wider native source audit and positive real length-30 control are under `verification/projective_nonunit/`. Linux execution enforces a native address-space limit; laptop execution requires the explicit RSS-monitor option. Every emitted level is published atomically and the final `complete.json` binds the exact lane, H, target dimension, binary, build and producer dependencies. A timeout leaves completed levels available for verification. Visited isotropic counts depend on the fixed target dimension; they are **not** the complete isotropic census. Projective and nonzero candidate counts are exact.

From the `distance_two_classification` directory, a local raw run is:

```sh
python -B baseline/projective_intervals/capture_wide.py \
  baseline/projective_intervals/domain30-wide/laptop.json \
  baseline/projective_wide/build-local/raw-projective-wide \
  results/laptop/projective30-r5plus \
  --workers 2 --threads 1 --worker-mib 2048 --memory-mib 6144 \
  --seconds 120 --job-seconds 3600 --local-rss-monitor
```

Use the task Python environment and its GMP shared-library directory, as described in `REPRODUCE.md`. `cluster/launch_nonunit30.py` freezes and registers the original cluster lanes; recorded finite replicas use the same immutable snapshot and a distinct results directory. Perlmutter's original two jobs each reserve at most one node-hour.

Before resolving outputs, run `verification/projective_nonunit/audit30_raw.py LANE RAW CAPTURE BINARY AUDIT`. It independently checks every completed physical matrix, exact distance-two coefficient, mixed triple constraint, tensor radical rank, receipt hash and census sum. A partial audit lists all missing tasks explicitly.

`resolve30.py` provides the ordinary per-candidate canonicalizer/width route. The faster `resolve30_bridge.py LANE AUDIT OUTPUT --audit-sha256 SHA` uses the separately reviewed `baseline/tensor_bridge` registries. Each reused output is justified by explicit bases for both physical tensors. Previously unseen tags receive one direct immutable legacy canonicalization per tag; an unseen tag does not necessarily represent a new output class. Width calculations retain the original independent caches and physical schedule checks. These results use the separate `d2-explicit-tensor-projective-task-v1` schema, with separate member-basis, anchor and width evidence. They never claim that reused tensor results were directly canonicalized for each matrix.

The bridge currently processes intrinsic dimensions through ten and explicitly defers any task with a larger candidate. Its publication records the precise resolved, missing and deferred task sets. `--reference` compares complete candidate dictionaries and censuses with ordinary resolved receipts; it also reuses their independently bound width caches. The full rank-five-through-eight regression covers 3,853 tasks and 2,669 candidates. Independent replay and six hostile/resume tests are in `verification/projective_nonunit/bridge30-independent-audit.json` and `bridge30-fault-tests.json`.

None of these interval publications alone certifies a complete length-30 classification: the unit-check sector, all remaining retained tasks, output equivalences, optimal widths and cross-length Pareto comparison must also be accounted for.
