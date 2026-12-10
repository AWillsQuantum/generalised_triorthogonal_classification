# Complete intrinsic dimension twelve sector through length 31

The scope is exact distance two, nonzero intrinsic output dimension twelve,
CNOT+S output equivalence, and simultaneous minimization of input T count n,
full row rank N, and compressed width w. This is one output-dimension sector,
not a claim of complete classification of all outputs through length 31.

The certified through-29 frontier supplies all 2,945 earlier classes: 41 at
(n,N,w)=(26,13,13) and 2,904 at (28,13,13). All are retained, including the
213 which do not occur in the length-30 unit-check inventory.

For alternating intrinsic-twelve outputs, the separately reviewed strict-even
reduction sends every length-30 protocol with check rank greater than one or
physical logical dimension greater than twelve to a unit-check witness of
length at most 28 and N=w=13. The only new alternating sector is consequently
the exhaustive nondegenerate unit-check length-30, physical-k=12 inventory.
Its 2,898,554 new classes each have N=w=13, the universal lower bounds. Its
2,732 repeated earlier classes are dominated by their retained earlier rows.
The 2,253 degenerate physical-k=12 flags have separately replayed strict
shortenings and do not add intrinsic-twelve outputs.

The separate nonalternating certificate proves that the only new intrinsic-12
sector at length 30 is check rank two, physical k=12, common bilinear rank two.
Its complete maximal seed catalogue supplies 154 physical witnesses in 99
original GQ12 classes, all at (30,14,13). Saturated N=n/2 strata are alternating,
including degenerate physical-k=13 flags. Earlier lengths cannot supply these
99 nonalternating classes; their N and w attain the independent lower bounds.

At odd n=31, q=12 and N=r+k<=floor(n/2) imply r<=3. For a full-support
triorthogonal check space of rank at most three, the indicator polynomial of
each nonzero syndrome has degree at most three and zero constant coefficient.
The check moments therefore make each nonzero syndrome multiplicity even,
contradicting odd n. This proof uses no alternation hypothesis and extends
both sectors to length 31 without adding a protocol.

There are thus 2,901,598 output classes and Pareto triples in this sector.
All prior and original GQ12 primary IDs are retained. NQ12 keys are the
reviewed global bounded-normalizer keys. FQ12L31 labels identify only the
complete finite alternating intrinsic-twelve sector through length 31;
their use at a higher cutoff requires explicit aliases or a proved extension.

The independent audit rechecks every SQL row/offset, raw representative,
bounded count and minimum representative, all finite equivalence bases,
all earlier normalized translations, and every published physical matrix
and output basis. Uniqueness of bounded normal forms, finite kernel-bucket
separation and physical enumeration completeness retain the explicitly pinned
reviewed proof/implementation boundaries. No full-isotropic census is inferred
from a projective or Pareto-only result.

To reproduce from the laptop repository, run from this directory:

```sh
clang++ -O3 -std=c++17 physical.cpp -o physical
/tmp/gt-coverage-venv/bin/python -B controls.py
/tmp/gt-coverage-venv/bin/python -B audit.py
```

Then run `publish.py --audit-sha256 <SHA256 of audit.json> <new output directory>`.
The publisher verifies its inputs again, streams deterministic CSV and gzip
JSONL, and compares every exported object and CSV cell with the source iterator
before publishing its certificate. Preserve the original certified output
directory and use a fresh destination for a reproduction. The checker has no
third-party native dependencies; the Python pipeline uses only the standard
library and the repository's independently reviewed streaming JSON parser.
