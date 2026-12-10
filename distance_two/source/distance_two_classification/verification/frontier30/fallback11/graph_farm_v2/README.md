# Portable positive graph farm

This isolated adapter runs the unchanged legacy q11 pairing-graph canonicalizer
on source-bound physical tensors. It supplies positive basis maps to the existing
fallback resolver. Missing results, time limits, and memory limits assert nothing
about equivalence or classification completeness. Every new anchor still passes
the unchanged independent final graph publisher.

The original 179-query farm, serial publisher, and parallel publisher releases
remain unchanged.

## Measured resource qualification

Perlmutter diagnostic job `62925568` used only previously certified outputs:
73 original tensors and 23 invertible basis changes. The two phases each replayed
all 96 original output IDs and explicit bases.

| Simultaneous native workers | Wall seconds | Sampled aggregate resident GiB |
|---:|---:|---:|
| 32 | 167.67 | 44.01 |
| 96 | 96.48 | 131.66 |

Linux imposes a 4 GiB address-space limit per native process; at most 96 workers
are admitted, with a 384 GiB aggregate reservation. The memory column is a
0.5-second sample, not a claim that sampling measures every instantaneous peak.
The diagnostic also passed ten real replay, checkpoint, tamper, and owned-process
cleanup controls. `qualification.json` seals the independent 192-result replay.
The job completed in 327 seconds, about 0.091 allocated node-hour.

The diagnostic used debug solely for known-example development/performance work.
`launch_regular.py` permits fresh finite work only on regular QOS, with explicit
task-home working directory, a 10–30 minute limit, and immediate locked job
registration. The first regular batch, `62925964`, returned all 42 maps in 81
seconds. The second batch, `62926029`, contains 94 disjoint fresh tensor words.

## Prepare and run

From `distance_two_classification`, using the task Python environment:

```sh
python -B verification/frontier30/fallback11/graph_farm_v2/extract_prefix.py \
  PREFIX/prefix-audit.json AUDIT_SHA QUERIES.json
python -B verification/frontier30/fallback11/graph_farm_v2/launch_regular.py \
  staging/q11-graph-farm-v2-PREFIX MANIFEST_SHA \
  verification/frontier30/fallback11/graph_farm_v2/qualification.json QUALIFICATION_SHA
```

The extractor checks the exact original fixture bytes, normalized record framing,
every selected physical matrix and tensor, and fixture-to-global ordinal mapping.
It excludes exact tensor words already covered by the published 625-map cohort
or the separately preserved original 179-query batch. Multiple new packets must
also be checked for duplicate tensor words; `fresh-batch-disjointness.json` records
that check for the first two batches. Distinct tensor words need not imply
distinct output classes.

Each content-addressed package pins the native binary/build and all runtime
sources. Per-query records are atomically committed and bind their exact input,
worker, source manifest, and explicit output basis. A failed call retains other
successful checkpoints for reuse; its own unresolved slot remains empty.

## Frozen partial handoff

```sh
python -B verification/frontier30/fallback11/graph_farm_v2/harvest.py \
  cluster/q11-graph-farm-v2-PREFIX-regular.json REGISTRATION_SHA
```

The harvester copies only completed per-query JSON, replays each positive result,
and freezes a private `checkpoints-ADMISSION_SHA` directory with `admission.json`.
It atomically updates `cluster/q11-graph-farm-ready.json` with the exact stage,
manifest, registration, snapshot, and admission pins. A newer snapshot must
preserve every previously published query hash. Earlier snapshots remain intact.

`admit.augment(groups, groups_pin, physical, base, destination, stage,
manifest_pin, checkpoint_directory)` creates a separate warm database using the
unchanged resolver tables. It matches actual target tensors, retains all original
canonical IDs, and pins the graph-farm admission. It does not modify a live
resolver database or skip the final independent publisher.

`release.json` binds this adapter's source/control assembly; the final four-sector
frontier watcher remains separately gated on the complete q10/q11 certificates.
