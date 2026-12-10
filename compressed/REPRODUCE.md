# Reproduce the compressed-footprint extension

This branch prepares the code and data for the second arXiv revision. It does
not assert that revision has already been posted. The version-1 paper release
is preserved by `paper-v1` and the `arxiv-v1` branch.

The domain is unchanged: generalised triorthogonal protocols of input length
at most 54 and exact distance at least 3, identified by intrinsic output under
CNOT+S. At each fixed output and **exact** distance, all three costs `(n,N,w)`
are minimised simultaneously. `N=k+r` counts every matrix row. `w` is the
minimum number of simultaneously live rows over allowed row-basis changes
and permutations of the input rotations; outputs remain live through the last
rotation. Both ends of a row lifetime include the rotation at that endpoint.
This is a circuit-row resource, without an additional architecture or routing
model. See [METHOD.md](METHOD.md) for the exact inclusive-rank formula and proof.

The public catalogue has 120 nondominated triples for 62 output classes:
107 at distance 3, nine at distance 4 and four at distance 5. Projecting away
`w` and taking the `(n,N)` frontier recovers all 74 original resource points.
Each row includes its actual matrix, column order, execution rows, reusable
slot assignment and an explicit output-equivalence basis. The catalogue is the
classification-only export, byte-identical to its archived source. Bibliographic
attribution tables are separate in [references/](../references/).

## Quick checks using this checkout

Use Python 3.11 or later. The witness check needs only the standard library.
Run from the checkout root:

```sh
python -B code/verify_release_integrity.py --allow-extra
python -B code/verify_protocols.py
python -B code/verify_output_factorisation.py
python -B compressed/code/test_release.py -v
python -B compressed/code/verify.py --output ../compressed-witness-audit.json
```

The first command checks this branch's file manifest. The two original protocol
commands check the unchanged version-1 namespace and witnesses. The compressed
verifier checks every matrix, exact distance and leading coefficient, explicit
output basis, literal row lifetimes and slot occupancy, Pareto dominance and
the original projection. It independently exhausts the threshold `w-1` using
the reverse flat search. These checks establish validity and exact width of
the 120 displayed witnesses; completeness requires the coverage replay below.

Both forward and reverse solvers are portable C++17 with no third-party library
dependencies. The reverse solver is faster on these 120 witnesses:

```sh
mkdir -p build
c++ -O3 -std=c++17 compressed/width/reverse.cpp -o build/gt-width-reverse
python -B compressed/width/test_width.py -v
python -B compressed/width/test_reverse.py -v
python -B compressed/code/verify.py --native build/gt-width-reverse --output ../compressed-both-widths.json
```

An `UNKNOWN` decision never counts as a proof. The native replay requires both
`NO` at `w-1` and `YES` at `w` for every row. See the solver [interface](width/README.md).

## Download and assemble the retained evidence

Obtain `compressed-evidence-v1.tar.gz` from the `paper-v2` GitHub release. Its
exact size, SHA-256, URL, every extracted member and the frozen research commit
are in [ASSETS.json](ASSETS.json). The asset contains the complete classification evidence and all historical
worker source snapshots needed by the provenance verifier. Its manifest records
the omission of two optional seed-provenance documents/fetchers; all numerical
seed inputs are retained. It contains no private attribution notes or `.git`
directory. The historical scheduled-job records describe the evidence's
origin; replay does not require either cluster, their accounts or paths.

Also download **all files from version 1** of the original Figshare dataset,
DOI `10.6084/m9.figshare.33717319.v1`, to an otherwise empty directory. Keep the
ZIP files intact. The matching [Figshare manifest](figshare-v1-manifest.json)
is frozen here. A later record version is not silently substituted.

```sh
python -m pip install -r requirements.txt
python -B compressed/code/delivery.py verify \
  --asset ../compressed-evidence-v1.tar.gz --figshare ../figshare-v1
python -B compressed/code/delivery.py assemble \
  --asset ../compressed-evidence-v1.tar.gz --figshare ../figshare-v1 \
  --destination ../compressed-audit
```

The destination must not exist and must lie outside both inputs. Assembly
hashes every input, rejects unsafe or repeated archive members, and creates
real local copies in `code/`, `research/`, `data/` and `source-history/`.
It needs approximately 5.9 GB in addition to the downloads. There are no
links back to a development checkout, home directory or temporary build.
Neither assembly nor replay downloads anything.

## Coverage and recovery replay

From the original checkout, run:

```sh
python -B compressed/code/audit_coverage.py ../compressed-audit \
  --output-directory ../compressed-coverage-replay
```

This reconstructs the through-48 pointing domain from the original Figshare
catalogues, checks every retained interval and logical-dimension partition,
checks the length-50 cover, reads the original native receipt archives, binds
source/job records to the exact historical source snapshots, checks all 19
recovery packages, and reconstructs the final length-54 ledger. The resulting
ledger must have no remaining parents and be byte-identical to the frozen
ledger. Finally it independently rechecks all 120 widths and re-exports a
byte-identical public catalogue. Its output is a fresh audit directory;
it does not overwrite the frozen evidence.

The distinction between this audit and re-enumeration matters. The original
space-classification and output/exact-distance exhaustion are inherited
finite-census premises. Retained native enumeration results are authenticated
and composed here, not all recomputed. Checksums or valid witnesses alone
are not completeness proofs. See the original [AUDIT_GUIDE.md](../AUDIT_GUIDE.md),
`research/METHOD.md` and `research/coverage/README.md` in the assembled workspace
for the reductions, exhaustive interfaces and explicit scope of each retained
proof. The original v1 two-delivery assembly/audit remains available through
`code/delivery.py`, as documented in [the preserved v1 README](../provenance/README-arxiv-v1.md).

## Fresh finite enumeration

The assembled workspace retains all algorithm sources, not just audit outputs.
For a small independent enumeration, from `../compressed-audit` run:

```sh
python -B research/coverage/test_census.py
python -B research/coverage/census.py --max-n 30 \
  --output fresh30.json --candidates fresh30.jsonl
python -B research/coverage/verify_frontier.py fresh30.jsonl fresh30.json \
  --output fresh30-independent.json
```

This small run is a genuine fresh enumeration, not a substitute for the much
larger length-54 census. For native scaling, build the original C++20/GMP/Bliss
implementation in `code/code/native/`, then the coverage kernel described in
`research/coverage/README.md`. The vendored Bliss source and build instructions
are included. The sources expose explicit complete parent ranges and logical
dimensions for redistribution; interrupted or unresolved decisions never close
an interval. Python's additional dependencies are NumPy and Zstandard from
`requirements.txt`. Retained Linux executables are provenance material;
rebuild locally rather than treating them as portable binaries.
