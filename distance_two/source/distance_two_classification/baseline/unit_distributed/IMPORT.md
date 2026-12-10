# Importing a complete distributed unit-check level

`import_level.py` converts a verified full-ledger materialization into the
unchanged staged raw-cache schema. Use it only after the seed, range shards,
full merge and materialization have completion receipts. The importer is
restricted to unit-check spaces at even lengths at most 28. It performs no
native enumeration and launches no cluster jobs.

The importer independently checks:

- the task, check space, exact domain hash, native binary and bound build sources;
- every ancestor full ledger, with all isotropic orbits retained, including
  nonprojective and zero-output subspaces;
- each seed's full-export command and each subsequent level's complete,
  nonoverlapping parent-range coverage;
- every segmented parent file against the original full ledger and the exact
  original parent-receipt bytes;
- exact key-based shard deduplication, retaining the earliest global parent and
  extension, and byte-equivalent merged row objects;
- the unit-check symplectic total at **every** level, using arbitrary-precision
  integer arithmetic;
- the materialization's ledger, receipt, binary and command bindings; every
  emitted physical matrix, projectivity, exact distance two, error coefficient
  and intrinsic tensor rank; and the full/projective/nonzero census distinctions.

The required chain may begin at a complete native `export` of any seed
dimension. A candidate-only raw cache is never a valid parent seed. The seed
enumerator and its pinned build are part of the completeness evidence; the
symplectic total is an independent check rather than a replacement for that
enumeration.

## Command

From the source snapshot root, for example:

```sh
python -B distance_two_classification/baseline/unit_distributed/import_level.py \
  distance_two_classification/baseline/tasks27-28.json \
  /task/scratch/distributed-raw-campaign \
  --task TASK_INDEX \
  --ledger /task/scratch/ledgers/n28-q6.jsonl \
  --raw /task/scratch/ledgers/n28-q6-raw.jsonl \
  --worker /task/scratch/build/unit-distributed/worker \
  --build /task/scratch/build/unit-distributed/worker.build.json \
  --parent-ledger /task/scratch/ledgers/n28-q5.jsonl \
  --parent-index /task/scratch/ledgers/n28-q5-index/index.json
```

Supply every earlier parent ledger and index needed to reach the complete seed,
using repeated `--parent-ledger` and `--parent-index` options. Each level's merged
receipt records the paths of its shard files; those files and their receipts
must remain accessible. After copying cluster evidence to another location,
use `--path-map OLD_PREFIX=LOCAL_PREFIX` to relocate stored shard paths without
editing any receipt. The build's source files must be present beneath
`--source-root`, which defaults to the repository/snapshot root.

Output is:

```text
CAMPAIGN/raw-cache/CHECK_ID/qNN.jsonl
CAMPAIGN/raw-cache/CHECK_ID/qNN.receipt.json
CAMPAIGN/raw-cache/CHECK_ID/qNN.import.json
```

The JSONL bytes, candidate matrices and candidate order are preserved exactly.
The import report binds the full evidence chain, domain, native build and
importer sources. The ordinary raw receipt binds that report and uses
`d2-staged-raw-level-receipt-v1` with the original `inputs` fields. It is published
last. Interrupted copying cannot create a valid completed receipt. Repeating an
identical import preserves completed data, report and receipt bytes and mtimes;
unequal existing evidence is rejected.

Run the unchanged grouped consumer with `--raw-worker` pointing to this
distributed native binary, so its hash matches the imported receipt. This is a
**processing-only** campaign: the distributed worker's CLI is not the staged
prefix generator's CLI. Preserve each raw ledger, import report, parent chain,
grouped archive and final task receipt together.

## Validation

`test_import.py` uses isolated copied fixtures. Thirteen checks cover relocation,
idempotent resume, missing ancestor/index, changed parent receipt/segment,
missing and overlapping ranges even after rebinding their container receipts,
negative segment indices, invalid physical matrices, false symplectic counts,
changed published bytes, and raising a low process file-descriptor limit within
its existing hard limit. Results are in `import-validation/final-faults-v3/audit.json`.

The nonempty length-26 dimension-six control has 37,455 full isotropic orbits
and nine qualifying candidates. The imported stream matches the original full
marked-code orbit keys and exact weights. The unchanged grouped consumer then
uses two legacy anchors, reproduces all nine original task outcomes, and passes
recomputed canonical-anchor and exact-width checks. The evidence files are
`n26-final-flag-comparison.json`, `n26-final-task-comparison.json`, and
`n26-grouped-consumer-replay.json` in `import-validation/`.

The length-28 dimension-three control imports all 263 isotropic orbits and zero
qualifying candidates, matching the original census. Separately, the existing
length-28 dimension-six raw data passes physical/intrinsic validation for all
22 candidates while preserving its distinct count of 23 projective orbits.
These controls do not claim completion of a new length-28 protocol interval.

The importer streams ledger, index, shard and raw validation; its merge heap
holds one row per shard. It raises the process soft file-descriptor limit to
the number of shards plus 64 when needed, without changing the hard limit; an
insufficient hard limit produces an actionable failure. It currently loads the existing immutable task-domain
JSON for task lookup. A future indexed task-domain interface can replace that
lookup without changing this evidence contract.
