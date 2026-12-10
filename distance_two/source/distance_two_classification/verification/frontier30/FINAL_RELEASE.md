The complete distance-two classification through length 30 is assembled in `results/frontier-through30/` only after all four independently certified invariant sectors are present. The original 156,633 through-29 Pareto rows must survive with exactly the same primary output IDs and `(n,N,w)` costs. No length-30 row can dominate an earlier input length.

The final watcher is `verification/frontier30/finish_union.py`. Start or resume it from `distance_two_classification` with:

```sh
/tmp/gt-coverage-venv/bin/python -B verification/frontier30/finish_union.py \
  --release-sha256 5fe6701b5f2e65ac3a2220a357a448ef9b0a193d9865a0c9557a0e9d53a3b91f \
  --watch
```

A nonblocking filesystem lock prevents duplicate watchers. `verification/frontier30/final-union-run/state.json` records the current phase. The watcher waits for the official q10 and q11 certificates and q10 presentation, then writes an immutable plan containing all four exact certificate hashes. Changed or missing previously admitted certificates cause failure. The producer and independent auditor are the same source-pinned implementations used for the 3.12-million-row partial control.

Writing occurs in a separate `.frontier-through30-attempt-NNN` directory. If writing is interrupted before a completed producer seal, that attempt is retained and a new attempt starts. Gzip/SQLite fragments are never interpreted as completed data. If the producer has finished, its output is reused and the independent audit restarts with a fresh audit path. The complete directory is renamed atomically to `results/frontier-through30/` after its independent certificate and all output hashes have been checked. Existing successful releases are verified, not overwritten. Old partial attempts are retained for review; cleanup is a separate decision.

Final files include `frontier.jsonl.gz` with source witnesses, the eight-column `frontier.csv` and `frontier.csv.gz`, `index.sqlite`, `publication.json`, and `certification.json`. The independent audit remains in the pinned run directory. Compact witnesses resolve through their original sector certificates and source corpora; finite-sector aliases keep their stated scope. The global certificate asserts exact distance 2, input length at most 30, output equivalence under CNOT and S, and Pareto minimization of input T count `n`, full footprint `N`, and compressed footprint `w`.

Performance estimates are in `final-resource-estimate.json` and its separate sample supplement. These are planning evidence, not classification certificates. The measured 3,120,930-row producer took about 228 seconds and its independent replay about 64 seconds. Larger SQLite indexes and competing disk work may slow the final pass. All production work remains gated on the actual final sector certificates.
