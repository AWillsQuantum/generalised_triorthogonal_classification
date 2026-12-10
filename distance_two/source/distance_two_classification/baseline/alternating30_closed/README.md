# Closed alternating sectors at cutoff 30

This assembly integrates only intrinsic dimensions `1..9,12,13,14`. Dimensions
10 and 11 are explicitly excluded. It introduces no new classification run and
admits no witness with input length above 30.

Sources are the mass-complete dimensions through eight, the complete global
nine-dimensional table restricted to length at most 30, the previously certified
cumulative twelve-dimensional table, and the complete thirteen- and
fourteen-dimensional sectors. All earlier classes absent from the new length-30
physical census are retained. The global nine-dimensional table has one class
whose minimum input is 32; it is excluded here.

`frontier.jsonl.gz` retains full physical witnesses, or compact unit-check
witnesses with logical/check masks, an explicit output basis and natural column
order. The copied `unit-width-certificate.json` certifies the compact schedules;
`extract.py` expands one into a literal matrix and schedule. CSV columns are
`output_id,intrinsic_k,d_Z,n,N,w,r,k`, matching the nonalternating assembly.

All existing primary IDs through intrinsic dimension 13 remain unchanged.
Fourteen-dimensional rows previously had local labels only. Their new display
ID is `LQ14L31_` followed by the exact previous `local_output_label`; that alias is
retained in each row. These are still finite-sector identifiers, valid for the
complete intrinsic-14 sector through 31. Existing `FQ12L31` and `FQ13L31` scopes
are likewise preserved, not promoted to universal canonical identities.

Reproduce into a **new** directory:

```sh
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/baseline/alternating30_closed/publish.py /absolute/path/to/new-output
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/verification/alternating30_closed/audit.py /absolute/path/to/new-output PUBLICATION_SHA256 /absolute/path/to/new-audit.json
```

The independent admission audit streams every output against the exact pinned
source, checks the CSV, preserves original IDs and all prior classes, verifies
the cutoff and sector invariants, and reconstructs sample literal schedules.
Previously independent physical/canonicalization/census audits remain explicit
dependencies; this integration does not repeat millions of canonicalizations.

To extract a physical witness after certification:

```sh
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/baseline/alternating30_closed/extract.py distance_two_classification/results/alternating30-closed-sectors CERTIFICATION_SHA256 OUTPUT_ID /absolute/path/to/new-witness.json
```
