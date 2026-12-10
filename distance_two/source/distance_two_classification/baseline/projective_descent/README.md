# Exact projective-only unit descent

This isolated worker starts with a complete maximal unit-check code ledger and
descends through **all projective** isotropic flags. Zero trilinear outputs stay
in the parent ledger. No output tensor canonicalization or footprint algorithm
changes here.

For an upper flag with logical coordinate labels `c_i`, the hyperplane with
nonzero functional `f` is projective precisely when `f` is absent from the set
of pairwise differences `c_i xor c_j`. The worker rejects these forbidden
functionals before child marked-code canonicalization. The induced dual
automorphism action and exact GMP orbit weights are unchanged from the full
descent worker.

Every isotropic upper extension of a projective child is projective. A child
with logical dimension `k` has exactly `2^(n-2-2*k)-1` upper extensions. Summing
all admissible functionals, weighted by each parent orbit size, and dividing by
this extension count therefore gives an independent exact projective mass.
The driver requires its deduplicated child mass to equal that number. Its
maximal seed is independently recanonicalized and matched to the projective
subset of a mass-certified complete self-dual ledger.

The output terminal record is `projective_census`, and the proof schema is
`d2-projective-descent-complete-v1`. **Neither contains a full isotropic orbit
count.** These files must not be passed to a consumer expecting the old full
`census` schema without a separate reviewed projective-coverage adapter.

Each completed chunk has immutable input/source/binary hashes, a complete
native footer and an adjacent receipt. Parent ranges are disjoint and cover
every parent. Duplicate children retain the earliest parent-range
representative, independently of completion order. Interrupted chunks publish
no receipt; retries reuse every complete chunk. Native process groups are
terminated on deadlines or parent termination. Empty projective levels are
valid and require no native invocation.

Build with the same pinned native objects as the original pipeline:

```sh
python build.py --native /path/code/code/native \
  --native-build /path/build/upstream --gmp-include /path/gmp/include \
  --gmp-library /path/libgmp.so --output /path/build/projective/worker
```

For example, create the length-28 maximal projective seed and its next level:

```sh
python level.py 28 13 CAMPAIGN --seed FULL/q13-ledger.jsonl \
  --worker BUILD/worker --workers 8 --chunk 8 --job-seconds 600
python level.py 28 12 CAMPAIGN --parent CAMPAIGN/q13-ledger.jsonl \
  --worker BUILD/worker --workers 8 --chunk 8 --job-seconds 1200
```

`cluster.sbatch CLUSTER SNAPSHOT N K WORKERS SECONDS [CHUNK]` builds in the
task's scratch tree, reads the pinned seed in the source snapshot, and writes
only to `results/SNAPSHOT-nN`. Submit a separate registered finite Slurm job
per level with `afterok` dependencies. Existing full-enumeration campaigns
remain independent references. Engaging and Perlmutter use separate builds
and receipts; overlapping scientific outputs are compared by exact marked
flags and weights, not by native candidate indices.

Initial controls reproduce the exact flag/weight sets for length 26 at
logical dimensions 12 and 11 (48 and 599 projective orbits), and length 28 at
dimensions 13 and 12 (158 and 4,366). Runtime tests cover native deadlines,
overall deadlines and parent-only SIGTERM with a resistant descendant,
identical resumes, and corrupted chunk rejection. Independent proofs and
recursive audits live under `verification/selfdual_descent/`.
