# Verification and reproduction

This release separates four operations: file integrity, checking particular witnesses, replaying the retained completeness evidence, and rerunning the enumerations. The first two work with the standard-library tools in this directory. Neither is advertised as a fresh enumeration.

## Integrity and table reading

Use Python 3.11 or later. Start with the source-checkout checks in the branch README. The release data manifest gives every public asset's byte length, SHA256, format and verification profiles. The primary table is pinned directly to the original authoritative certificate, not merely to a caller-supplied table label.

```sh
python -B distance_two/release.py verify --data ../distance-2-data --profile table
python -B distance_two/release.py verify --data ../distance-2-data --profile table --scan-table
python -B distance_two/release.py verify --data ../distance-2-data --profile witnesses
python -B distance_two/release.py verify --data ../distance-2-data --profile proof
```

These commands authenticate the assets assigned to the selected profile. The optional table scan also checks all 59,345,665 row costs and dimensions. It uses bounded memory and does not rebuild the 21 GB development SQLite index. Output-class uniqueness and Pareto exhaustion remain claims of the separately retained source-sector proofs and their independent union audit.

The optional `index` command independently checks the exact distinct-output count and rejects repeated cost triples while constructing its own lookup database. The complete release validation built all 59,345,665 rows and 59,345,523 IDs in 211 seconds on the development laptop, producing a 5.63 GB database. Allow roughly 10 GB for the index and temporary files; runtime varies with storage. A separate 100,000-row control also checked lookup equality and failure behavior.

An alternate manifest requires an explicit `--manifest-sha256`. Absolute asset names, parent traversal and symlinks outside the supplied data directory are rejected. Verification is entirely offline after the listed assets have been downloaded.

## Source layout

`source-manifest.json` identifies the original mathematical source files and their exact hashes. It includes finite-domain generation, canonicalization, code/flag enumeration, output normalization, width algorithms, exclusion proofs and independent auditors. Historical source variants use their recorded paths, rather than replacing older bytes with a later implementation. Shared upstream native source and bundled Bliss remain in the inherited `code/` tree.

Some scientific scripts originally used sibling `code/`, `research/` and `distance_two_classification/` directories. Assemble that layout without external repositories or the original development machine:

```sh
python -B distance_two/workspace.py ../distance-two-reproduction
python -B distance_two/release.py download --data ../distance-2-data --profile proof
python -B distance_two/release.py unpack --data ../distance-2-data --workspace ../distance-two-reproduction --profile proof
```

The source destination must be new and outside the checkout. Source assembly checks the retained D2 sources and every copied shared file against the checkout manifest. Data unpacking verifies the full parts, inventories, all 75,333 regular allowlisted members and their destinations, then installs each file atomically. It can be rerun after interruption: identical files are checked and reused; changed files fail rather than being overwritten. Zstandard is needed for three evidence archives (`python -m pip install -r requirements.txt`).

All downloads total about 7.65 GB, including the direct table. The four evidence archives expand to about 12.23 GB. The full witness JSONL, physical raw derivatives and fresh native enumerations need additional space; reserve tens of GB for optional replay and more for a full rerun. Keep metadata projections distinct from original bytes: the public manifest explicitly records their original and public hashes. None of these commands upgrades a projected receipt into an original-hash receipt.

Full native regeneration needs a C++20 compiler, GMP development headers/library, Python packages from `code/requirements.txt`, and Zstandard where compressed source catalogues are read. A fresh build emits a new build identity; never change an old receipt to claim it used that rebuilt binary. No cluster account or archived home directory is needed. Commands may be run on a local machine or inside a user-provided batch allocation.

From the assembled workspace root, build and test the shared native dependency with a system-installed GMP:

```sh
python -B code/code/native/build.py --build-dir build/upstream --test
```

The builder also accepts `--cxx`, `--gmp-include` and `--gmp-library` for nonstandard installations. On macOS a nonstandard shared GMP may additionally require the corresponding library directory in `DYLD_LIBRARY_PATH`. The source package includes the original guarded Bliss builder and D2 native builders, which retain explicit source, object and library checks. For example:

```sh
python -B distance_two_classification/verification/canonical_scaling/q14/build_checked.py --bliss-source build/upstream/dependencies/bliss-0.77/src --library-only --output build/checked-bliss
python -B distance_two_classification/baseline/length30_31/build.py --native-build build/upstream --checked-bliss-build build/checked-bliss --output-dir build/d2-workers
```

These reusable workers support more than the released cutoff; building them does not extend the classification. Their default inputs are command-line matrices, not an automatic cluster campaign.

## Deterministic large-sector reconstruction

The largest sector is distributed as exact sorted tensor keys and physical ordinals, prior records, fallback records and all extraction receipts. Its 6.66 GB JSONL need not be downloaded. From the assembled workspace root, the original exporter runs without modification:

```sh
python -B distance_two_classification/verification/unit_native_output/export_multiplatform_frontier_v2.py \
  --groups distance_two_classification/results/unit30-q11-complete-normalization/groups/groups.json \
  --groups-sha256 691d1f98a5fde102368a4448186cf4ee18dfe1b4a97c2b0785fb520f95d895a0 \
  --prior distance_two_classification/verification/unit_native_output/prior_registry/retained/manifest.json \
  --prior-sha256 29fd8d040e94b279d513cec886041dc5ecbf4fc55c18b19074de58175350db44 \
  --fallback distance_two_classification/results/unit30-q11-complete-normalization/fallback/resolution.json \
  --fallback-sha256 1927323cdddee1d8e6107b6e84a6c1bcbf4fb5a097dc359d86fc36a83f004755 \
  --output rebuilt/q11-frontier.jsonl.gz
```

The expected output is 52,721,578 rows, 6,659,189,373 bytes, SHA256 `951d49daa6b4d33cefdbace67f41ab03bffa041c7038413af9cca76cc4188198`. Its new report records the local execution paths; that report is not expected to have an old report's hash. The exporter checks its source streams and exact original per-range receipts, preserves all 44,707 prior IDs, and never serves as a new standalone completeness certificate.

Physical q11 matrices are retained in an exact reversible canonical-record transport. To restore the original ordered 72-byte records:

```sh
python -B distance_two_classification/verification/canonical_transfer/build.py build/shuffle.so
python -B distance_two_classification/verification/canonical_transfer/codec.py restore \
  distance_two_classification/data/q11-canonical72-transport rebuilt/q11-canonical72.bin \
  --manifest-sha256 1b286d3d8e8a698d1dff7d3b554ed3592053d6008186ec4015000062bb5e3bc4 \
  --library build/shuffle.so
```

The restore checks every chunk, unshuffles the bytes and verifies the original whole-file hash. It resumes from a verified completed prefix. The result has 105,379,031 records, 7,587,290,232 bytes, SHA256 `1d49ede9bfe76b8431fcabf73d80f57d6868dc45cc809c2cdf4c1b7f17d31a34` (the transport manifest is authoritative). Each record's bytes `[12:56]` are the eleven big-endian 32-bit physical logical rows; the check is the 30-bit unit row. Deriving raw44 is a literal record slice, not another enumeration. The original normalization and independent physical replay sources consume those rows when a fresh output-basis check is required.

The other sectors and final union retain their source inputs and auditors. Some metadata receipts have public path projections. Resolve them using the member inventory's separate original/public digest map; do not feed a projected receipt to an unchanged original-hash check and silently bypass the failure. A complete fresh rerun can produce new source/build/receipt identities. Retained certificates plus explicit projection mappings and fresh numerical replay are different evidence from reproducing every historical receipt byte.

## Mathematical pipeline

The source tree has the following principal components. They retain their original command-line help and source-bound receipt contracts.

| Stage | Source location in the assembled `distance_two_classification/` tree |
| --- | --- |
| Full-support check-code domain and complete parent/rank sweeps | `analysis/check_domain_fast.cpp`, `analysis/check_sweep.py`, `analysis/verify_check_sweep.py` |
| Exact logical tasks and proved exclusions | `baseline/tasks_exact.py`, `analysis/propose_logical_pruning.py`, `analysis/verify_logical_pruning.py` |
| Native flag enumeration and projective descent | `baseline/marked_layers/`, `baseline/selfdual_descent/`, `baseline/projective_descent/` and the accompanying independent auditors |
| Rank-two maximal gluing and complete descent | `baseline/rank2_gluing/`, `verification/rank2_gluing/` |
| Output canonicalization and explicit basis replay | `baseline/length30_31/`, `verification/intrinsic_normalization/`, `verification/unit_native_output/` |
| Inclusive-rank compressed width | sibling `research/width/` and `research/verification/width.py` |
| Final four-sector combination and independent retained-prior check | `verification/frontier30/union.py`, `union_contract.py`, `union_audit.py` |

Some reusable implementation filenames mention a larger supported length. This release certifies only exact distance 2 and `n <= 30`. It includes no claim that those larger domains are complete.

Regenerate in fresh output directories. Completed source receipts, exact parent intervals, canonical keys and output bases must all agree before a new completeness certificate is formed. An interrupted run is not complete, and a positive witness is not a missing-domain exclusion. Resource-dependent canonicalization fallbacks must retain unresolved records until an exact original canonical key or a fully evidenced finite class is established.

## Original certification contract

The final certificate combines four independently complete invariant sectors: nonalternating outputs; alternating outputs except intrinsic dimensions 10 and 11; alternating dimension 10; and alternating dimension 11. Its independent union audit checks source-row equality, cost/witness preservation, disjoint output sectors, exact row/class counts, and all 156,633 earlier rows. No new length-30 protocol can remove an earlier row by input-count dominance.

The original final certificate remains unchanged in `provenance/certification.json`. The data release identifies the actual evidence closure and public metadata projections. Asset-integrity reports do not fabricate new completeness certificates, and the small sample never satisfies a full-domain gate. Full independent regeneration is possible from the supplied algorithms and finite sources but may require substantial compute and temporary storage.
