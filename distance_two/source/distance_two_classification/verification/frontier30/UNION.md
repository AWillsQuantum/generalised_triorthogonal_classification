# Final four-sector union at cutoff 30

`union.py` streams the disjoint union of:

1. Complete nonalternating outputs through 30.
2. Closed alternating dimensions `1..9,12,13,14` through 30.
3. Complete alternating intrinsic dimension 10 through 30.
4. Complete alternating intrinsic dimension 11 through 30.

It preserves every source ID, all three costs, and the full or compact
reconstructable physical witness. The first two sectors are already certified.
The latter two require their final complete-sector certificates; positive
cohorts, incomplete ancestry, or an unresolved fallback stream cannot substitute.

The external plan binds every certificate by SHA256. It also binds the complete
through-29 source and the structural length-30 domain preflight. Every prior
`(output_id,n,N,w)` must be retained **exactly**: an input-30 protocol cannot
dominate an earlier input count. An independent streamed audit compares every
output record, CSV field, indexed cost, output-sector type and source digest.
Only that audit creates the final `certification.json`, and only with all four
complete sectors present.

`partial-plan.json` is an immutable two-sector control. Its tested output is
`results/frontier30-partial-union`: 3,120,930 rows, 3,120,788 classes and all
11,862 prior rows belonging to the two admitted sectors. The remaining 144,771
prior rows belong to the two missing sectors and stay explicitly pending.
Neither the partial publication nor its independent audit claims full closure.

Copy the partial plan to a new final-plan file and add the following entries
only after the real certificates exist:

```json
{
  "role": "alternating10",
  "certificate": "results/alternating10-through30/certification.json",
  "certificate_sha256": "ACTUAL_CERTIFICATE_SHA256",
  "publication_sha256": "ACTUAL_PUBLICATION_SHA256",
  "format": "q10_official_minima"
}
```

```json
{
  "role": "alternating11",
  "certificate": "results/unit30-q11-v1/certification.json",
  "certificate_sha256": "ACTUAL_CERTIFICATE_SHA256",
  "format": "jsonl_gz",
  "file": "frontier.jsonl.gz"
}
```

The q10 adapter reads the officially sealed one-byte minima table and bound
52-byte physical witnesses. It retains catalog indices, prior IDs and physical
masks. The independent audit additionally matches every derived eight-column
row against the official `frontier.csv.gz` and publication. The q11 adapter
copies the separately certified deterministic JSONL, including ordinal/basis
references for compact witnesses. Scoped finite identifiers keep their original
scope and aliases.

Run from the repository root, using fresh output paths:

```sh
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/verification/frontier30/union.py PLAN_JSON PLAN_SHA256 NEW_OUTPUT
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/verification/frontier30/union_audit_v2.py PLAN_JSON PLAN_SHA256 NEW_OUTPUT PUBLICATION_SHA256 NEW_AUDIT_JSON
```

`--partial` is accepted only for an explicitly incomplete plan and cannot create
a final certification. `union_gate_controls.py` tests missing certificates,
wrong pins and incomplete q10/q11 cohorts. `q10_adapter_controls.py` verifies two
real length-30 matrices, one prior alias, and malformed-index/trailing-byte/cost
rejections without creating a production certificate. All results are bounded
in memory; SQLite supplies disk-backed identity and cost indexes.

The strengthened v2 auditor directly verifies source-stream hashes against each
sector certificate, and q10 minima/positive/alias files against the official
certificate evidence. Its complete two-sector replay is
`partial-union-audit-v2.json`; the original v1 source/audit remains archived.
