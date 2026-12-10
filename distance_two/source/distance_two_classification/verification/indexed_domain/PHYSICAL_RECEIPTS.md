# Indexed physical and staged-cache audit

`physical_receipts_v2.py` freezes published task receipts and copies only their
referenced raw levels, raw execution records and candidate caches. Missing
referenced files can be fetched from the task's cluster results directory with
`--site engaging`. No complete JSON task-domain export is needed.

The externally pinned `selected32-33-audit.json` establishes the complete retained
task selections and SQLite domain identities. Each observed receipt must be a
selected, supported task and equal `Domain.lookup(index)`. This auditor reports
only the published subset; it never claims whole-domain completion from it.

The final n32 snapshot is `physical32-published-final/audit.json`:417 receipts,
415 unique tasks,98 unique candidates. The two duplicate receipts agree
scientifically. All original receipts and referenced caches are copied into the
snapshot. Sources and compiled binaries remain hash-bound. The exact cache
identities, source closures, raw execution/level bindings, candidate order,
census weights, matrix, distance/coefficient, schedule, tensor radical rank and
legacy output-word formatting are checked. Width optimality is inherited from
the pinned exact width-solver cache; its schedule is independently replayed.
The report does not claim a second independent proof of width optimality.

`physical33-control-final/audit.json` agrees exactly with the previously audited
n33 local cohort on20 receipts and56 candidates. It exercises relocation and the
local compiled binaries; the actual n32 receipts exercise the Engaging builds.
`physical-receipt-fault-audit.json` records nine hostile cases, including rebound
cache identities and an explicit intrinsic14 rejection. Existing first-version
audits and `physical_receipts.py` are immutable; v2 adds independent low-pivot
tensor-rank replay and publishes its enlarged certificate atomically.

The registered compiled binary/build pairs are the reviewed local and Engaging
length33 raw derivative plus the length31 tensor worker. Other platform binaries
require an explicit separately reviewed registry extension. Intrinsic dimensions
at most13 retain the existing exact output-ID schemes. Intrinsic14 and unknown
schemes fail closed, even if a supplied cache has plausible word counts.

For a fresh batch, use a fresh snapshot destination:

```sh
python3 -B distance_two_classification/verification/indexed_domain/physical_receipts_v2.py \
  RESULT_FOLDER_1 RESULT_FOLDER_2 \
  --snapshot NEW_SNAPSHOT_DIRECTORY \
  --selection-audit-sha256 25e3eb88a34836b86822fe5fc8bd992c8b19c5af099babb04072ea44be07def3 \
  --site engaging
```

Omit `--site` when every referenced file is already local, including frozen
snapshot folders. Optional `--compare-audit OLD_AUDIT.json` requires exact n33
task receipt hashes and candidate counts to agree with that earlier audit.
