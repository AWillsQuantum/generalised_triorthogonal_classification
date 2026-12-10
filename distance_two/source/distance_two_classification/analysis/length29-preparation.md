Length 29 is prepared but has not been executed. The complete through-30 check-space source contributes 513 check spaces of ranks 4–7. Expanding every physical logical dimension allowed by `N = k+r <= floor(29/2) = 14` gives 4,448 tasks; the maximum required `k` is ten. Intrinsic output dimension is at most physical `k`, hence at most ten. The manifest's supported-dimension setting is thirteen, and no required task is unsupported.

The exact pruning certificate excludes 3,490 tasks and retains 958 tasks in 177 check spaces. Both the separate proof-certificate verifier and the independent implementation in `verification/pruning/independent_filters.py` pass; every applicable reason and every retained task agrees between implementations. The complete interval manifest was also compared against its hash-bound source with `baseline/merge.py:validate_interval_domain`.

| Quotient dimension | Retained check spaces | Retained tasks | Maximum physical logical dimension |
| --- | ---: | ---: | ---: |
| 3 | 5 | 6 | 2 |
| 6 | 12 | 40 | 5 |
| 7 | 15 | 40 | 5 |
| 8 | 7 | 35 | 6 |
| 9 | 3 | 19 | 7 |
| 10 | 15 | 85 | 7 |
| 11 | 33 | 189 | 8 |
| 12 | 23 | 131 | 8 |
| 13 | 8 | 37 | 8 |
| 15 | 56 | 376 | 10 |

One broad batch is reasonable: there is no analogue of length 28's quotient-dimension-26 unit-check tail. For separate completion boundaries, use quotient dimensions 0–13 (121 groups, 582 tasks) and 14–15 (56 groups, 376 tasks). The existing minimum/maximum quotient filters preserve immutable task identities. On a whole Perlmutter regular CPU node, 64 independent raw workers with one augmentation thread provide a conservative first run; increase to 128 after aggregate RSS measurements support it. Separate processing can use 120 canonical workers, eight width workers and a 448-GiB canonical budget. Canonical and width processes run concurrently, so this leaves 128 CPU workers in total. At intrinsic dimension ten the adapter reserves two GiB per canonical process, so 120 such processes fit that reservation budget. These reservations are scheduling estimates, not enforced per-process memory limits; retain node headroom and inspect actual RSS. Use bounded walltimes and retain complete-level and candidate caches on retries. No job was submitted for this preparation.

The existing frozen `raw-prefix-worker-q13` accepts input lengths only through 28. Execution therefore requires a separately named and reviewed build with a length-29 cap; changing the manifest's dimension setting does not change that native limit. No larger tensor canonicalizer is required: this interval needs neither intrinsic dimension eleven nor the dimension-twelve line-graph scheme. Preserve the current worker and all prior certificates.

Files to stage together, with hashes bound by [../baseline/logical-pruning29-summary.json](../baseline/logical-pruning29-summary.json):

- `baseline/tasks29.json`
- `baseline/logical-pruning29.json`
- `baseline/logical-survivors29.json`
- `baseline/logical-pruning29-verification.json`
- `verification/pruning/independent-29.json`
- The immutable `data/check-spaces-through30.json` source and separately reviewed native/Python source snapshot.

Reproduce the domain and proofs into fresh filenames using these commands from the repository root:

```sh
python3.12 -B distance_two_classification/baseline/tasks_exact.py \
  distance_two_classification/data/check-spaces-through30.json \
  --minimum-length 29 --maximum-length 29 --supported-logical-dimension 13 \
  --output NEW_TASKS29.json
python3.12 -B distance_two_classification/analysis/propose_logical_pruning.py \
  NEW_TASKS29.json NEW_PRUNING29.json
python3.12 -B distance_two_classification/analysis/verify_logical_pruning.py \
  NEW_PRUNING29.json --output NEW_VERIFICATION29.json
python3.12 -B distance_two_classification/verification/pruning/independent_filters.py \
  NEW_TASKS29.json --output NEW_INDEPENDENT29.json
```

Construct the selection from the certificate's `survivor_task_indices` and bind both manifest and certificate SHA256s, as shown in [../REPRODUCE.md](../REPRODUCE.md). Compare retained indices and mapped proof reasons between both verifiers before staging. No certificate or result for an earlier length is replaced by this preparation.
