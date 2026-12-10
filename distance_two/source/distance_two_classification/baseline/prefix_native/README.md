This experimental copy of the GMP-exact full orbit enumerator reuses the
complete level-i logical subspace orbit list to reach level i+1, and invokes a
callback after every level. It does not change production worker sources.

For the unfiltered enumeration used in this classification, the extension
equations, source automorphisms and canonical-parent test are independent of
the final requested logical dimension. The target dimension only stops the
loop. The branches in which the target dimension changes a tensor filter,
primitive test or fused seed are all disabled. Consequently one run through
q_max has exactly the same intermediate orbit lists as separate runs to each q.

Serializing an intermediate level copies the orbit nodes. In particular,
canonicalizing a small-group local key cannot mutate the augmentation state.
Representatives, group orders, orbit sizes and sums remain exact. Diagnostic
search-node counts can include different serialization work; they are not
classification invariants.

`prefix_worker.cpp` is a counting prototype. It prints each level's full,
projective and nonzero-output census, without output-tensor canonicalization or
width optimization. It has no task receipt format and must not be substituted
for `worker-exact` in production. `build_prefix.py` accepts the same native build
and GMP arguments as `build_exact.py`.

`worker_prefix_exact.cpp` is the production extension. It emits the same ordered
candidate and census records as `worker-exact`, flushing stdout at each complete
q level. Its separate tensor header supports dimensions through twelve while
retaining the existing canonical output convention. The adapters in
`prefix_production/` bind and atomically publish completed native levels and
then independently verify matrices, distance and exact width. Allow at least
16 GB per worker when dimension twelve output tensors can occur.

The optional environment variable `D2_PREFIX_THREADS` selects 1 to 256
augmentation threads; the default is one. Each child records its parent index.
Threads process their assigned parent indices in increasing order, and the
duplicate merge retains the child from the earliest parent. Within one parent,
the extension traversal is serial. Thus representative selection agrees with
the serial first encounter, independent of scheduling and thread count. This
changes neither the canonical-parent test nor which intermediate nodes survive.
Candidate and census sequences match the original worker on all 103 baseline
levels at one, two and four threads.

A native resume extension can serialize
all augmentation nodes, or retain every isotropic orbit representative at a
completed level and reconstruct its canonical form and automorphism generators
before proceeding. These checkpoints must bind the check basis and exact
worker source. Merely retaining projective candidate rows is not enough:
nonprojective intermediate subspaces can extend to projective final subspaces.
The current adapter preserves finished q tasks and recomputes the prefix when
an interrupted native process is restarted.

For an equal-work timing comparison, `D2_PREFIX_SINGLE=1` makes the counting
prototype restart separately for every q. Without it, all q share one prefix
traversal. Both modes print the same level censuses.
