# Generalised triorthogonal protocols of exact distance 2 through length 30

## Choose a branch

| Branch | Classification | Relationship to the paper |
| --- | --- | --- |
| [`arxiv-v1`](https://github.com/AWillsQuantum/generalised_triorthogonal_classification/tree/arxiv-v1) | Exact distance at least 3 through length 54, minimising input count and full footprint. | Companion to [arXiv v1](https://arxiv.org/abs/2609.30860v1). The branch adds navigation and a citation note. The `paper-v1` tag preserves the original release. |
| [`arxiv-v2`](https://github.com/AWillsQuantum/generalised_triorthogonal_classification/tree/arxiv-v2) | Exact distance at least 3 through length 54, adding compressed footprint as a Pareto objective. | Code and data for the second revision. See the [arXiv record](https://arxiv.org/abs/2609.30860) for posted versions. |
| [`distance-2`](https://github.com/AWillsQuantum/generalised_triorthogonal_classification/tree/distance-2) | Exact distance 2 through length 30, minimising input count, full footprint and compressed footprint. | Standalone companion classification released in this repository. |

**Using a protocol from this repository?** Please cite Adam Wills, Shubham P. Jain and Shraddha Singh, [*Classification of Generalised Triorthogonal Codes through Length 54*](https://arxiv.org/abs/2609.30860).

This branch contains the standalone **exact-distance-two** classification. At fixed nonzero intrinsic output up to CNOT and S, it minimises input T count `n`, full footprint `N`, and compressed footprint `w`. The certified frontier has **59,345,665 Pareto triples for 59,345,523 output classes**. Every one of the 156,633 previously certified through-29 rows is retained with its original output ID and costs.

`N = k + r`, where `k` counts every logical row and `r` counts check rows. `intrinsic_k` is the dimension after removing the output tensor radical; it need not equal `k`. Distance is exactly 2 throughout this branch. No result above length 30 is claimed here.

## Authorship and AI assistance

Authors: **Adam Wills, Shubham P. Jain and Shraddha Singh**.

Developed by Adam Wills with substantial assistance from ChatGPT (OpenAI) in
implementation, testing and computational analysis. Adam Wills directed the
research and takes responsibility for the released results.

Please use [CITATION.cff](CITATION.cff) for software citation and the protocol citation above when using a protocol. The inherited v1 implementation and theory remain available as shared foundations; the branch-specific interface is in `distance_two/`.

## Try the small self-contained example

Python 3.11 or later is sufficient for these checks; no third-party Python packages or cluster access are needed.

```sh
python -B distance_two/release.py package-check
python -B distance_two/release.py sample
python -B -m unittest discover -s distance_two/tests -v
```

The sample consists of twelve unchanged rows from the certified frontier. The independent elementary checker verifies matrix rank, projectivity, all mixed trilinear constraints, exact distance two, the leading error coefficient, intrinsic dimension and a literal compressed schedule. It does not rerun output canonicalization or infer completeness from these examples. [Sample and data format](distance_two/DATA_FORMAT.md)

## Use the full table

The [distance-2-v1 release](https://github.com/AWillsQuantum/generalised_triorthogonal_classification/releases/tag/distance-2-v1) supplies the data assets described by [the pinned data manifest](distance_two/data-release.json). Download the files required for the `table` profile into a separate directory, without renaming them. The table is the original certified gzip CSV, with eight columns:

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

Here `R` is the full row space and `H` the check space. Both sets include the current rotation. `w` is the minimum over column orders and allowed row presentations. It counts live protocol qubits under this circuit model; it is not a hardware-layout area estimate. At fixed output and exact distance, dominance compares all three costs `(n,N,w)` componentwise and requires at least one strict improvement.

The original [final certificate](distance_two/provenance/certification.json) is retained byte for byte. Its four source sectors are nonalternating outputs, alternating dimensions other than 10 and 11, alternating dimension 10, and alternating dimension 11. Their completeness evidence and independent union replay are distinct from table integrity and positive-witness checks. The release provides readers, source code and an explicit map of the packaged scientific evidence. Regeneration can require substantial computation; verification never silently substitutes a partial campaign for a complete result.

The data and documentation licensing scope remains described in [LICENSE_DATA.md](LICENSE_DATA.md); third-party notices remain in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The original software has no newly assigned license in this branch.
