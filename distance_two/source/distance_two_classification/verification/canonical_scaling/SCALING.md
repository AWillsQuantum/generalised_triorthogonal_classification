# Canonicalization scaling after length 26

The exact line-gadget graph is ready for the isolated production v2 worker. Its correctness and frozen source hashes are in `LINE_GRAPH_AUDIT.md` and `line-graph-certification.json`. It reduces the graph constants substantially but still scales as 4^q in intrinsic output dimension q.

| Intrinsic q | First possible input length from N<=n/2 | Line-graph vertices | Line-graph edges | Measured or extrapolated graph RSS |
|---|---:|---:|---:|---|
| 12 | 26 | 2,806,441 | 19,571,370 | 4.47 GB measured on four CCZ blocks |
| 13 | 28 | 11,205,289 | 78,289,578 | 12.64 GB measured on a length-28 selfdual witness |
| 14 | 30 | 44,780,201 | 313,166,506 | approximately 50–72 GB, unmeasured |
| 15 | 32 | 179,038,889 | 1,252,682,410 | approximately 200–290 GB, unmeasured |
| 16 | 34 | 715,991,721 | 5,010,762,410 | approximately 0.8–1.15 TB, unmeasured |

The extrapolations scale the two measured peaks by four per additional output qubit. Canonical-search memory depends on the tensor and its symmetries, so these are planning estimates rather than bounds. A 512 GB node plausibly accommodates one q=15 canonicalization with substantial remaining memory, subject to an initial monitored pilot. This representation cannot support a general q=16 promise on that node. At q=16 total edges also exceed 32-bit range, so some Bliss global counters require a separate audit. Through q=13 there are direct successful executions, and current production uses at most q=12.

The tensor-stage graph ceiling is separate from the complete-classification ceiling. Source-domain enumeration and the number of logical subspace orbits can become limiting earlier. A staged design is useful: the full logical prefix needs to be traversed once, while independent matrix candidates can subsequently be canonicalized and width-checked in separate workers. It prevents every graph invocation from carrying the complete prefix state and makes memory-based scheduling straightforward.

The exact centroid reduction provides a second useful avenue. For a nondegenerate tensor, compute its centroid and solve X^2=X by linear algebra, then split at its primitive idempotents. This is a complete, polynomial-size reduction to unique indecomposable components. The prototype handles basis-mixed direct sums through dimension 16 in a fraction of a second, and hostile tests cover repeated extension-field blocks and radical quotients. Large direct sums can therefore be reduced to small component canonicalizations. The q=13 selfdual witness is indecomposable, so this shortcut does not remove the general graph requirement.

A future canonical scheme can sort complete indecomposable component keys, preserving multiplicities, then concatenate their canonical bases. `CENTROID_AUDIT.md` proves that this is a complete invariant. Introducing those keys directly would change the current canonical-key convention. For the current v2 scheme, the decomposition descriptor can instead serve as an exact cache/equivalence descriptor that maps to an already established v2 key. Neither approach may silently replace existing keys.

Contraction ranks and centroid dimensions alone are incomplete invariants. They are suitable for distinguishing cases and guiding later search, but equal values do not justify merging outputs. Likewise, centroid dimension greater than one does not prove decomposability: the tested F4, F8, F16 and F32 centroids are fields and have no nontrivial idempotents. The Frobenius-kernel calculation explicitly handles that obstruction.

The defensible current planning conclusion is that tensor canonicalization memory permits progression to lengths 28 and 30, with length 32 a plausible one-large-worker target on 512 GB hardware. Full classification at those lengths remains conditional on completion of the independent source and logical-orbit domains and all exact width checks.
