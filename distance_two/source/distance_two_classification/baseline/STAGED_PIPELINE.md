The next throughput improvement is to separate exact logical enumeration from
output-tensor canonicalization and width optimization. The current shared
prefix saves repeated augmentation, but each level waits for all its tensor
graphs before the next logical dimension can begin. A preemption during that
work forces another prefix traversal.

1. A separate raw prefix worker should emit projective, nonzero, exact-distance-
   two witnesses in the existing deterministic order, without canonicalizing
   their output tensors. Each record contains n, k, r, check and logical rows,
   error coefficient and exact orbit size. A completed level ends with the same
   exact census as the current worker. The native driver atomically publishes
   each raw level with its worker, domain, check-space and q identities.
2. A standalone tensor worker should take the logical rows of one candidate,
   compute its tensor radical and intrinsic quotient, and use the same dispatch
   as prefix v2: lexicographic through intrinsic dimension six, pair graph v1
   through eleven, and line graph v2 from twelve. It returns the canonical
   words and scheme. This operation is independent of every other candidate.
3. A separate width task can verify the full matrix, exact distance and error
   coefficient and compute the optimal width without waiting for the tensor
   worker. The width and canonicalization results each bind the complete raw
   candidate hash and their exact implementation hashes.
4. A task assembler waits for every raw candidate in a completed level. It
   restores their original order, checks candidate count and weighted orbit sum
   against the raw census, and emits the existing final logical-task result
   schema. Its execution metadata identifies all three implementations and
   the raw-level receipt. The existing Pareto merger can consume these results.

The raw worker must retain all isotropic intermediate orbit representatives,
including nonprojective and zero-output ones. The emission filter never
changes the augmentation frontier. Completed raw levels provide a complete
candidate ledger but do not by themselves provide output-class coverage.

Per-candidate results should be atomically published. A timeout during one
large tensor graph then loses only that candidate's calculation. Restarting
canonicalization or widths should not rerun the native enumeration. If the
native stage itself times out, its completed raw levels remain reusable, and
the next native invocation may initially recompute the prefix from zero while
checking those levels byte for byte. A later augmentation checkpoint can save
every isotropic orbit representative and reconstruct automorphisms on resume.

Canonicalization concurrency needs a memory budget, independently of the
augmentation thread count. The measured line graph at intrinsic dimension
twelve uses about 4.5 GB in isolation, and dimension thirteen about 12.7 GB.
The original pair graph at dimension eleven used more memory in a complete
worker than in an isolated test. Allow additional process overhead and schedule
large candidates separately instead of assigning one tensor process per CPU.

An exact reusable tensor cache can key on intrinsic dimension, the complete
raw tensor coefficient vector in its supplied basis, canonicalization scheme
and implementation hash. Identical vectors necessarily have identical output
classes, even when their protocol matrices differ. The cache must include
linear and repeated-pair coefficients as well as distinct triples; alternating
tensors are only a subset of the domain. A hash of a few tensor invariants is
not an output-isomorphism certificate.

Regression should compare raw candidate ledgers and complete censuses against
the current native worker, and compare assembled candidate and schedule records
against current receipts. It should also interrupt a tensor task midway,
retain its completed peers, resume with a different concurrency setting and
obtain exactly the same assembled result. Publication must reject mismatched
implementation hashes and incomplete candidate sets.
