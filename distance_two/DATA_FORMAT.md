# Distance-two data formats

The primary CSV has exactly these columns:

| Field | Meaning |
| --- | --- |
| `output_id` | Retained CNOT+S output-class identifier. |
| `intrinsic_k` | Output tensor dimension after removing its radical. |
| `d_Z` | Exact Z distance; always 2 in this release. |
| `n` | Number of input T states, at most 30. |
| `N` | Total matrix rows, including every logical row. |
| `w` | Minimum compressed live-row footprint. |
| `r` | Number of check rows. |
| `k` | Number of logical rows; `N = k + r`. |

Several rows may share an output ID because their three costs are incomparable. The 59,345,665 rows describe Pareto points, not every physical protocol or every matrix basis. They represent 59,345,523 distinct outputs. Do not compare different exact distances, and do not treat `intrinsic_k` as a substitute for `k` in the full footprint.

`frontier.csv.gz` is the original certified byte stream. Decompression recovers the original CSV, including its column order. The downloadable manifest records SHA256 and byte length for each asset. Its authoritative certificate pin is `9f54e7d002c41d4ded24c7a30d43c9e342c948650ddc876c1fe048fcab46d3f3`.

## Explicit sample witnesses

`sample.jsonl` contains twelve complete original rows, one JSON object per line. `sample.json` gives their exact zero-based ordinals in the certified final JSONL, the full stream's hash and the sample hash. The sample is positive evidence only.

An integer physical row uses bit `j` for original column `j+1`. A `generator_matrix_rows` string lists bit zero first. Logical rows precede check rows. `schedule.order_1based` is a permutation of the original column numbers; `rows_in_execution_order` uses this permuted coordinate order. Its first `k` rows are output representatives, and its last `r` rows span the same check space. Outputs remain live through the last rotation. A check ends at its final nonzero column. Both endpoints are inclusive.

The elementary sample checker derives the exact distance-two coefficient by summing `m(m-1)/2` over equal check-syndrome fibres. Nonzero check columns exclude weight-one errors, and pairwise distinct full columns make every equal-check pair logically nonzero. It checks the full mixed trilinear conditions, so this shortcut is applied only to a valid physical matrix.

The schedule check reconstructs the inclusive prefix/suffix rank formula and checks its attained maximum. If that maximum equals `intrinsic_k+1`, the universal lower bound also certifies optimality. Other optimality claims remain in the retained complete width evidence. The sample checker does not pretend that the printed output ID alone proves canonical equivalence.

## Compact full-release witnesses

Large sectors use compact physical-corpus ordinals and explicit changes of basis instead of repeating every matrix in a public table row. The data manifest and witness evidence resolve those references. Normalization words are meaningful only with their recorded scheme, basis and scope. Original IDs and prior aliases are retained; finite-sector IDs are never promoted to universal normal forms.

Public metadata may replace operational filesystem prefixes. Such a file is listed with both its public digest and original digest and an explicit projection description. A projected file must not be described as byte-identical to the original, and its public digest must not be compared directly to an original historical pin. Numeric payloads and the primary CSV remain unchanged.

## Local SQLite lookup schema

`release.py index` creates schema `d2-public-local-table-index-v1`. Its `protocols` table contains the eight CSV fields, with SQL column names `input_n` and `full_N` for `n` and `N` because SQLite identifiers are case-insensitive. The primary key is `(output_id,input_n,full_N,w)`. The `metadata` table records the original CSV hash, classification certificate, complete row/class totals and the limited lookup-cache scope. `release.py query` exposes the original CSV names again. No physical witness or new scientific certificate is invented by this index.

The database is built at a private `.partial` filename and published only after the exact counts and SQLite consistency check pass. Interrupted builds can be discarded or preserved; rerun with a fresh output name. A completed index is never overwritten. It is distinct from the original 21 GB development index, which is not a release download.
