`replay_union.py` is a separate final composition/physical replay adapter for the ordered parallel checker. The original `projective_distributed/replay_leaf.py` and `replay_union.py` remain unchanged and are authenticated against literal SHA256 pins before any original helper is imported.

The command line is the original union-replay interface plus `--threads 1..64` (default1):

```sh
python -B verification/projective_parallel/replay_union.py \
  --index INDEX --index-sha256 INDEX_SHA \
  --union UNION_DIRECTORY --union-sha256 UNION_MANIFEST_SHA \
  --inputs CHILD_AUTHORITIES --inputs-sha256 CHILD_AUTHORITIES_SHA \
  --audit-worker verification/projective_parallel/build/audit \
  --audit-build-sha256 PARALLEL_BUILD_SHA \
  --scratch NEW_TEMPORARY_ROOT --output NEW_CERTIFICATE \
  --threads 8 --seconds 3600 --complete
```

The local `build.py::checker` authenticates the caller-pinned build receipt, actual binary, all original/parallel native sources and generated C++ bytes. `--threads` explicitly sets `D2_AUDIT_THREADS`; the native worker also enforces the available Slurm CPUs. The native ABI is unchanged: `audit n k final.bin child.bin ... --physical --ranks NEW_RANKS`.

Every original source-leaf certificate must have exactly the frozen original source map. Recursive union certificates may carry either the frozen serial map or this adapter's qualified map. New `sources` keys use `projective_distributed/...` and `projective_parallel/...`, so the two replay implementations cannot be confused. `independent_checker` binds the parallel checker/build/generated source and `parallel_execution` records the requested thread count. The original `d2-distributed-independent-union-v1` result schema and all scientific fields are preserved.

All original coverage, disjointness, parent ancestry, canonicalizer/campaign identity, exact full-key/automorphism union, physical matrix, mass, intrinsic-rank and ordered rank-sidecar checks are unchanged. A partial source collection remains partial even if its scalar mass happens to equal the full sector mass. The original frozen wrappers do not automatically admit the new qualified source map; downstream code must explicitly adopt this reviewed implementation.

`test_replay_union.py --output NEW_CONTROL_DIRECTORY` compares genuine n16 complete and partial ancestry to the original receipts at one and four threads. It also tests nested serial/parallel union authority and rejects nine source/build/scope/coherent-content faults. `replay-validation-v1/audit.json` is the immutable result. These two-record native controls validate adapter contracts; large native correctness/performance controls belong to the separate ordered-parallel worker review.
