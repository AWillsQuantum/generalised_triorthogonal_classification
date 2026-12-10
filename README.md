# Generalised triorthogonal protocols of distance 2 through length 30

## Classifications

| Branch | Scope | Paper or release | Classification Table |
| --- | --- | --- | --- |
| [`gt_54_arXiv_v1`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v1) | Generalised triorthogonal protocols through length 54 at distance at least 3, minimising input count and full footprint. | Companion to [Classification of Generalised Triorthogonal Codes through Length 54, arXiv v1](https://arxiv.org/abs/2609.30860v1). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v1) | [PDF · 74 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/paper-v1/length-54-v1-classification-table.pdf) |
| [`gt_54_arXiv_v2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v2) | The same classification with compressed footprint added as a Pareto objective. | Companion to the second revision of the [same paper](https://arxiv.org/abs/2609.30860). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v2) | [PDF · 120 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/blob/gt_54_arXiv_v2/references/references.pdf) |
| [`gt_distance_2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_distance_2) | Generalised triorthogonal protocols at distance 2 through length 30, minimising input count, full footprint and compressed footprint. | Standalone classification by Adam Wills with no associated paper at present. [Software and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/distance-2-v1) | [CSV.gz · 1.60 GB](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/distance-2-v1/distance-2-frontier-through30.csv.gz) |

If you use a protocol from this branch, the preferred citation is Adam Wills, Shubham P. Jain and Shraddha Singh, [*Classification of Generalised Triorthogonal Codes through Length 54* (arXiv:2609.30860)](https://arxiv.org/abs/2609.30860).

The paper covers the length-54 classification at distance at least 3. It does not contain the standalone distance-2 results.

This branch contains the standalone **distance-two** classification. At fixed nonzero intrinsic output up to CNOT and S, it minimises input T count `n`, full footprint `N`, and compressed footprint `w`. The certified frontier has **59,345,665 Pareto triples for 59,345,523 output classes**. Every one of the 156,633 previously certified through-29 rows is retained with its original output ID and costs.

`N = k + r`, where `k` counts every logical row and `r` counts check rows. `intrinsic_k` is the dimension after removing the output tensor radical; it need not equal `k`. Distance is exactly 2 throughout this branch. No result above length 30 is claimed here.

## Authorship and AI assistance

Author: **Adam Wills**.

Developed by Adam Wills with substantial assistance from ChatGPT/Codex (OpenAI) in
implementation, testing and computational analysis. Adam Wills directed the
research and takes responsibility for the released results.

If you use the software or data, cite [Adam Wills’s distance-2 release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/distance-2-v1). The inherited v1 implementation and theory remain available as shared foundations; the branch-specific interface is in `distance_two/`.

## Try the small self-contained example

Python 3.11 or later is sufficient for these checks; no third-party Python packages or cluster access are needed.

```sh
python -B distance_two/release.py package-check
python -B distance_two/release.py sample
python -B -m unittest discover -s distance_two/tests -v
```

The sample consists of twelve unchanged rows from the certified frontier. The independent elementary checker verifies matrix rank, projectivity, all mixed trilinear constraints, distance two, the leading error coefficient, intrinsic dimension and a literal compressed schedule. It does not rerun output canonicalization or infer completeness from these examples. [Sample and data format](distance_two/DATA_FORMAT.md)

## Use the full table

The [distance-2-v1 release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/distance-2-v1) supplies the data assets described by [the pinned data manifest](distance_two/data-release.json). Download the files required for the `table` profile into a separate directory, without renaming them. The table is the original certified gzip CSV, with eight columns:

```text
output_id,intrinsic_k,d_Z,n,N,w,r,k
```

```sh
python -B distance_two/release.py download --data ../distance-2-data --profile table
python -B distance_two/release.py verify --data ../distance-2-data --profile table
python -B distance_two/release.py read --data ../distance-2-data --limit 20
python -B distance_two/release.py read --data ../distance-2-data --output-id GQ10_0000000000000000000000000000000000005d2000e627fc
```

Readers stream the table with bounded memory. The compressed CSV is about 1.60 GB; full scans take longer than the sample checks. `verify --scan-table` additionally checks every row's dimensions/resource constraints and the exact row count. Hash verification checks the table against the authoritative certificate; it does not repeat the mathematical enumeration or establish output equivalence anew.

For repeated output-ID lookups, build a local SQLite database from the authenticated CSV:

```sh
python -B distance_two/release.py index --data ../distance-2-data --output ../distance-2-index.sqlite
python -B distance_two/release.py query --index ../distance-2-index.sqlite --output-id GQ10_0000000000000000000000000000000000005d2000e627fc
```

This database is a derived lookup cache with a documented local schema; it does not replace the original proof database. The builder checks all rows, duplicate Pareto triples and the final class/row totals before publishing the completed index. Downloads resume using `.partial` files, and only files passing their complete SHA256 checks receive the final filename.

Witness and proof assets have separate manifest profiles. Compact witnesses retain their source sector, physical ordinal, basis record and earlier-class alias when appropriate. An output name is an identifier, not a gate decomposition; finite-sector identifiers retain their stated scope. [Evidence and reproduction guide](distance_two/REPRODUCE.md)

## Resource definition and evidence

For a column order, the optimum live-row width is

```text
max_j (rank(R restricted to columns 1..j)
       + rank(H restricted to columns j..n) - r).
```

Here `R` is the full row space and `H` the check space. Both sets include the current rotation. `w` is the minimum over column orders and allowed row presentations. It counts live protocol qubits under this circuit model; it is not a hardware-layout area estimate. At fixed output and distance, dominance compares all three costs `(n,N,w)` componentwise and requires at least one strict improvement.

The original [final certificate](distance_two/provenance/certification.json) is retained byte for byte. Its four source sectors are nonalternating outputs, alternating dimensions other than 10 and 11, alternating dimension 10, and alternating dimension 11. Their completeness evidence and independent union replay are distinct from table integrity and positive-witness checks. The release provides readers, source code and an explicit map of the packaged scientific evidence. Regeneration can require substantial computation; verification never silently substitutes a partial campaign for a complete result.

The data and documentation licensing scope remains described in [LICENSE_DATA.md](LICENSE_DATA.md); third-party notices remain in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The original software has no newly assigned license in this branch.
