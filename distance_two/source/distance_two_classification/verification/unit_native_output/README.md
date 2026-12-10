# Fixed-record unit output pipeline

Status: source-reviewed native implementation and bounded local controls.
No complete length30/k11 output classification is claimed. The full compact
physical census and ancestry certificate are still prerequisites.

Sources and mathematical scope are described in PROOF.md. The original
normalizer source and all certified output-ID conventions are preserved.

Build two executables using the existing reviewed checked-Bliss build:

```sh
python build.py --checked CHECKED_BLISS_DIRECTORY \
  --gmp-include GMP_INCLUDE --gmp-library GMP_LIBRARY_FILE --output BUILD/worker
python build_audit.py --output BUILD/audit
```

Prepare a complete plan only after the producer proof and independent ancestry
audit have both been published and externally pinned:

```sh
python plan.py --input q11-logical-u32be.bin \
  --proof q11-ledger.proof.json --proof-sha256 PRODUCER_SHA \
  --audit q11-independent-ancestry.json --audit-sha256 AUDIT_SHA \
  --chunk 65536 --output plan.json
```

The prototype pilot used a separate `--pilot` contract. Its local indices are
explicitly unrelated to final global q11 ordinals.

Run disjoint finite lanes from a registered cluster allocation, using explicit
CPU affinity coordinated with the parent agent. Example resource settings:

```sh
python run.py --plan plan.json --plan-sha256 PLAN_SHA \
  --input q11-logical-u32be.bin --worker BUILD/worker \
  --worker-build-sha256 WORKER_BUILD_SHA --audit BUILD/audit \
  --audit-build-sha256 AUDIT_BUILD_SHA --output CAMPAIGN \
  --shards 16 --shard LANE --workers 8 \
  --memory-mib 3072 --total-memory-mib 25088 \
  --seconds 3300 --native-seconds 600
```

Linux address-space caps are mandatory unless the explicit local-control
override is requested. A shared monotonic deadline includes hash verification,
checkpoint replay and final publication. Completed immutable ranges survive
timeouts. Failure to finish a range is not an unsupported tensor result.

The final normalization collection must verify the union of all interval
receipts before exact external key grouping. Primary ID translation, resolution
of every unsupported class, and the complete Pareto/width certificate are a
separate publication stage; this implementation has not silently introduced
that stage or claimed that unresolved records are equivalent.

The final controls are `validation-final/audit.json`, `gl-final/audit.json`,
`faults-final/audit.json` and `runtime-final/audit.json`. They cover actual n30
physical rows, all three statuses, old-native key equality, changed logical
bases and coordinate order, corrupted bytes, coherent checkpoint corruption,
exact resume and termination of resistant descendants.
