# New-campaign deployment

The reviewed builder is `build_production.py`. It never regenerates C++ sources,
never overwrites a different build, and validates the pinned native build's source
receipt before linking. The existing staged adapter and merger remain unchanged.

```sh
python3 distance_two_classification/baseline/marked_layers/build_production.py \
  --native code/code/native --native-build ORIGINAL_NATIVE_BUILD \
  --output-dir NEW_BUILD --cxx g++ \
  --gmp-include GMP_INCLUDE --gmp-library GMP_LIBRARY \
  --checked-bliss-build CHECKED_BLISS_BUILD --with-flag-checker
```

Outputs, each with a `.build.json` receipt:

- `raw-worker-layers`: audited exact raw enumeration, n<=28 and k<=13.
- `tensor-worker-q13`: unchanged tensor source and key schemes, linked with the
  checked Bliss archive. Only emitted with `--checked-bliss-build`.
- `marked-flag-key`: original full-word graph equivalence checker. Only emitted
  with `--with-flag-checker`.

`CHECKED_BLISS_BUILD` comes from the reviewed `build_checked.py --library-only`
helper. Its `build.json`, archive and copied headers are verified; reduced-limit
libraries used for overflow tests are rejected. Build receipts bind source,
compiler, native objects, pinned native-build evidence, Bliss and GMP identities.

Run the unchanged `staged_production/pipeline.py` with these raw/tensor binaries
and a **new output campaign**. Preserve the old campaign and all its completed
raw levels, candidate caches and task receipts. Never copy old per-index candidate
caches into the new campaign: marked-code representatives and order can differ.
The existing hashes already enforce that separation.

To avoid unnecessary duplicate tasks, derive a bound unresolved-task selection:

```sh
python3 distance_two_classification/baseline/marked_layers/select_missing.py \
  DOMAIN.json SURVIVORS.json NEW_SELECTION.json --existing OLD_CAMPAIGN
```

The original completed receipts are retained, with a separate hash-bound inventory.
This is a submission-time snapshot. If old jobs subsequently finish overlapping
tasks, compare the results before assembling one receipt per task for the merger.
The unchanged merger deliberately rejects differently represented duplicate task
records; do not weaken its comparison to only the Pareto frontier or parameters.

Compare completed raw levels as soon as both workers publish their final census:

```sh
python3 distance_two_classification/baseline/marked_layers/compare_raw_levels.py \
  OLD_CAMPAIGN/raw-cache/CHECK_ID/q08.jsonl \
  NEW_CAMPAIGN/raw-cache/CHECK_ID/q08.jsonl \
  --flag-checker NEW_BUILD/marked-flag-key --output RAW_EQUIVALENCE.json
```

This checks receipt hashes, the complete exact census, each marked-code orbit,
its exact weight, intrinsic dimension, distance and error coefficient. It compares
by the original full-word graph's key, never by native candidate index. This does
not require waiting for tensor canonicalization or width computation.

For completed downstream task receipts:

```sh
python3 distance_two_classification/baseline/marked_layers/compare_receipts.py \
  OLD_CAMPAIGN/task-000303-orbits.json NEW_CAMPAIGN/task-000303-orbits.json \
  --flag-checker NEW_BUILD/marked-flag-key --output TASK_EQUIVALENCE.json
```

This additionally compares output IDs, canonical tensor words/schemes, N and w;
it validates both physical matrices and both constructive width schedules.
Only physical bases, coordinate ordering, schedule and candidate ordering may
vary. Optimality is inherited from the completed receipts; comparison does not
repeat the optimal-width search.

For merging, prefer every already completed old receipt, and add new receipts only
for task indices absent from that retained set. Keep alternate receipts and the
equivalence certificates in their original campaigns. Supply the unchanged merger
with a disjoint receipt view (one chosen receipt per task), preserving source-path
and SHA256 inventory and each receipt's native/cache evidence. Do not delete or
rewrite either campaign to manufacture agreement. Completeness still requires the
usual whole-domain coverage and independently checked pruning certificates.
