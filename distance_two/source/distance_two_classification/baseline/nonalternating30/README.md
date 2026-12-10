# Complete nonalternating sector through length 30

`results/nonalternating-through30/certification.json` admits the complete exact
distance-two sector whose intrinsic tensor has a nonzero diagonal or nonzero
repeated-index bilinear form. It combines the certified cumulative frontier
through 29, every resolved length-30 check-rank-three-through-eight task, and the
complete rank-two publication. Rank-one full-support protocols are alternating.

The publication preserves original output IDs. Bounded normal forms are joined
only through the pinned, explicitly replayed original-to-normal bases. Original
unsupported graph IDs remain global graph IDs. The named registry contains some
identities learned at larger lengths; **only identities are reused**. Every cost
and physical witness admitted here has length at most 30.

The `frontier.json.gz` contains 181,682 Pareto rows for 181,540 output classes.
`frontier.csv` and `frontier.csv.gz` have columns
`output_id,intrinsic_k,d_Z,n,N,w,r,k`. Every JSON row retains its original physical
witness and schedule. `attained-costs.jsonl.gz` and `costs.sqlite` retain all
194,583 distinct admitted cost triples, one unchanged witness per triple, source
location and source-row multiplicity. The prior source is already a complete
Pareto frontier; this is not an archive of every dominated earlier physical flag.

Dominance is componentwise in `(n,N,w)`, at fixed output and exact distance two,
with at least one strict inequality. No rank-two minimum-physical-dimension
shortcut is applied across different check ranks.

Reproduce into a **new** directory from the repository root:

```sh
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/baseline/nonalternating30/merge.py /absolute/path/to/new-output
/tmp/gt-coverage-venv/bin/python -B distance_two_classification/verification/nonalternating30/audit.py /absolute/path/to/new-output PUBLICATION_SHA256 /absolute/path/to/new-audit.json
```

The first command pins all authoritative sources in code and prints the new
publication digest. The second independently reconstructs every cost, witness,
identity and Pareto antichain before creating a certification. It also checks
the entire nonzero-diagonal projection against the separate certified sector.
This certificate excludes alternating outputs; their remaining sectors must be
completed separately before a whole-classification statement through 30.
