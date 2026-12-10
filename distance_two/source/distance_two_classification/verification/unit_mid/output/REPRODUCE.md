# Unit-check length28 output resolution

The physical input domains are the independently audited projective descents for k=10,11,12, with 835370,96825,4366 nonzero physical flags respectively. The ordinary full-isotropic census is not asserted by these task receipts. The input manifest is `staging/unit-mid-input-2d91eda77bdcf283/manifest.json`, SHA256 `2d91eda77bdcf2834aab431cf10976de4deb0cd6cd8f8be109a216512f8c77ec`, under `distance_two_classification`.

All required physical raw files, normalized parts and chunks, immutable input/source snapshots, exact compiled native workers and build receipts, old direct-anchor exports, targeted fallback results, and final task receipts have been fetched to this laptop. Cluster execution is not needed to read or verify the completed evidence.

The pinned normalizer source is SHA256 `79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc`. It uses a GL-invariant bounded spanning graph and returns an explicit basis. Its invariant unsupported branch remains distinct from the bounded branch. Original checked graph canonicalization resolved all required unsupported nondegenerate physical outputs. The expanded-cap experiment in this directory was not used for any published identity.

## Completed task receipts

Paths are relative to `distance_two_classification/results`.

| Physical k | Directory | Physical flags | Strictly shorter degenerate flags | Intrinsic-k classes | New normalized primary IDs |
|---|---|---:|---:|---:|---:|
| 10 | `unit-mid-q10-v1` | 835370 | 2345 | 100063 | 98818 |
| 11 | `unit-mid-q11-v1` | 96825 | 527 | 44699 | 8328 |
| 12 | `unit-mid-q12-v1` | 4366 | 85 | 2937 | 59 |

Each directory contains `identity.json`, `unit{k}-pareto-task.json`, and `preparation.json`. The identity hashes, in the same order, are:

- k10: `1c128ed2e9ce68612f6e00c6ec4569d93e8af216f86bc9c169e27f4347a573b0`
- k11: `14af9562fc476da6ec7d3d555d80a807b4bb9216a02fdf1451465f87e227f08d`
- k12: `8211aab03faf969462da10c62b683d283670e57884044fe98d56062260416498`

The receipts are Pareto-complete for their one physical task: they retain every nondegenerate output class with explicit physical rows, canonical basis, N=w=k+1, and schedule. Degenerate flags are omitted only using the pinned constructive strict shortening theorem, which realizes each output at even length at most26 with intrinsic space costs. That dominance is specifically within the exact-distance-two classification.

Existing output IDs from the entire prior through28 frontier and the isolated n29 domain remain primary. Additional imported legacy anchors also keep their original IDs. New bounded outputs use `NQ{k}_...`, with the exact global identity defined by the pinned normalizer. These are not finite-sector descriptor labels. Future old-key receipts must be translated through the explicit identity manifests; they must not be merged by raw ID spelling alone. New aliases cannot change a previously published primary ID.

## Verification and reproduction

`full-normalization-audit/audit.json` has SHA256 `216e6cfcfa3d7f8e4bc835adadf39d7528c48c96a6547bd5f9a6da834affec13`. It independently replays all936561 physical records and all10408 prior abstract IDs, validates every chunk/input/result binding and ordered coverage, and builds an exact SQLite key index. Its `complete_output_resolution=false` records the normalizer's unsupported branches; their subsequent exact legacy resolution is bound separately in the task receipts. It is not a claim that the finished task receipts leave those outputs unresolved.

To rerun the collector, use `collect.py` with the pinned input/source manifests, `results/perlmutter/unit-mid-4493b9b8d6ae1cb3`, and `builds/perlmutter/normalize.build.json`, writing a fresh output directory. The frozen runner is `staging/unit-mid-4493b9b8d6ae1cb3` and its manifest hash is `4493b9b8d6ae1cb39079a465a38aba89916b3aa4da80dfb20d4fd6a054b8375d`. Do not overwrite existing audits.

The original k11 receipt uses `q11-q12-registry-audit`; k10 uses `full-normalization-audit`. Run `prepare_unit.py 11 AUDIT NEW_OUTPUT --targets results/perlmutter/unit-mid-fallback11-1f0e979404fbd688`, or `prepare_unit.py 10 AUDIT NEW_OUTPUT`. The k12 preparer is `prepare_q12.py`. These preparers preserve the exact evidence identities used at publication. The retained imported anchors are under `legacy-anchor-import-verified`; earlier interrupted import directories are not authoritative.

`engaging-perlmutter-comparison.json` records byte-identical full normalization answers for421278 records across15 independently executed parts. The parent classification also performs separate laptop native replay and task-receipt admission before its guarded frontier merge. No generic legacy merger should consume the new namespace without those identity bridges.

## Execution accounting

The three authentic Perlmutter interactive allocations consumed21.7778 allocated hardware-thread-hours in total (10.8889 physical-core-hours assuming SMT2, or0.08507 fractional256-thread node-hours). Subsequent bounded steps used spare capacity in the already registered regular allocation62910019 and add no new node allocation. Their measured CPU/RSS and exact registration files are retained separately. Engaging batch accounting is in `engaging-batch-accounting.txt`; do not sum step and allocation rows twice.

All16 still-pending initial Perlmutter duplicate batch jobs were canceled after complete normalization verification, recorded in `pending-duplicates-cancelled.json`. No root-owned raw worker or other campaign was canceled. There are no remaining unit-mid compute workers.
