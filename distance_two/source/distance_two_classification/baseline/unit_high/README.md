# Unit28/k13 identity and frontier integration

This isolated adapter admits the complete unit-check, physical-k=13 level at
input length 28. It preserves all physical rows, the full isotropic census, and
the exact physical costs N=w=14, including the ten tensor-degenerate candidates.
Those ten candidates retain previously certified output IDs.

The first registry has 135 intrinsic-13 output classes. It retains 109 existing
legacy graph IDs. Its other 26 primary IDs have the explicit `FQ13L29-` prefix.
These are finite-sector identities, justified by the complete, independently
audited intrinsic-13 sector through input length 29. They are not asserted to be
universal canonical tensor keys. In this length range, intrinsic dimension 13
forces n=28, r=1 and physical k=13; the full-support check is the unit vector.
Bounded classes have exact canonical tensor words and explicit quotient bases.
Unbounded singleton classes are separated by exact invariant descriptors from
every other member of the exhaustive sector.

`results/unit-high28-v1/identity.json` is pinned by SHA-256
`d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7`.
`verification.json` replays every candidate basis and width schedule. The
separate hostile audit is `verification/unit_high/hostile-audit.json`.

Run from the repository root, substituting the chosen Python interpreter:

```sh
python3 -B distance_two_classification/baseline/unit_high/merge.py \
  --identity distance_two_classification/results/unit-high28-v1/identity.json \
  --identity-sha256 d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7 \
  --unit-receipt distance_two_classification/results/unit-high28-v1/unit-high-task-001101.json \
  -- distance_two_classification/baseline/tasks27-28.json OTHER_RESULT_FOLDERS \
  --output NEW_FRONTIER.json
```

The arguments after `--` are the unchanged original merge arguments, including
optional certified baseline and exclusion certificates. Do not include an
ordinary duplicate receipt for task 1101. Existing lower-dimensional receipts
and baseline IDs remain unchanged. The guarded merger rejects other intrinsic-13
receipts and domains outside the pinned scope, then uses the original coverage,
exact-distance and three-cost Pareto code. It publishes the distinct schema
`d2-scoped-output-task-frontier-v1` atomically. An ordinary merger cannot use
that frontier as a certified baseline. The included unit-only smoke frontier
is explicitly incomplete; it is not a through-length classification.

The scoped task has a different schema and filename from ordinary task receipts.
Do not rename it or feed it into generic receipt ingestion. Any later merger
must verify this registry and preserve its finite length scope explicitly.

For more direct legacy anchors, download into a fresh staging directory and use
`import_legacy.py DOWNLOAD DESTINATION --audit NEW_AUDIT.json`. Every witness and
prior file is verified before append; differing existing files are rejected.
Then run `prepare.py NEW_DIRECTORY --prior-manifest OLD_IDENTITY.json` and verify
the new registry with both its trusted SHA and `--parent-identity`. Primary IDs
never change. Newly available legacy IDs become explicit aliases of existing
finite-sector IDs. An alias is not a second output class. The guarded merger
continues to reject ordinary duplicate unit-task receipts, avoiding mixed-name
double counting.

This adapter does not yet process unit28/k12, arbitrary future intrinsic-13
protocols, or cutoffs beyond 29. Those require their own complete identity
admission proof.
