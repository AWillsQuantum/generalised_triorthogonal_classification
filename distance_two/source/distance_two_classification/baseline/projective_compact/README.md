# Exact compact projective union

This is a new consumer of the frozen lossless compressed native campaign. It
does not change enumeration, tensor output keys, or any completed prior receipt.
Its final proof schema is `d2-projective-descent-canonical-key-complete-v1`.
It must receive a separate independent ancestry certificate before admission.

## Representative rule

The marked key consists of the `(n,r,k)` header, canonical check RREF, and full
canonical row-space RREF. For the unit check, the key has `k+3` uint32 words.
`canonical-full-rref-drop-leading-row-unit-v1` takes all full RREF rows except the
leading row as logical rows, and takes the all-ones check. The decoder verifies
that the full rows are descending reduced echelon form, that their leading pivot
is `n-1`, and that the unit reduces to zero. Consequently the unit has coefficient
one on the dropped row and the remaining rows are a complement. It separately
checks mixed parity, physical projectivity, exact dimensions and intrinsic cubic
rank. Aut and orbit weight are preserved. Physical rows can differ from former
earliest-occurrence representatives; byte equality of those old rows is not
claimed.

## Storage and completeness

Each native occurrence becomes its complete big-endian uint32 key followed by
the exact automorphism order as a big-endian unsigned128 integer. At n30/k11 this
is72bytes. The original zstd files and every original stdout digest are retained.
Partitioning independently checks each decompressed stream, ordered keys,
weights, immutable source/binary binding, and the indexed parent incidence footer.
All32 partitions are disjoint modulo the immutable global range ID; each contains
64 binary bucket files. The hash bucket is `crc32(key_bytes)&63`.

The portable C++ union sorts bounded in-memory runs and then merges them, checks
Aut equality on duplicate complete keys, and publishes sorted unique records.
The final merge rejects any duplicate across the disjoint buckets. All zero-output
projective flags are retained. Exact projective mass must equal independently
counted parent incidence divided by the exact upper-extension count. There are no
invented all-isotropic counts.

The reducer writes the canonical binary, full JSONL ledger, nonzero candidate
JSONL with a projective census, and fixed logical masks. `q11-logical-u32be.bin`
contains exactly11 big-endian uint32 masks per flag in full canonical-key order,
including any zero-output flags. Its hash/count are in the final proof. This
supports subsequent restriction tests without another physical descent.

## Portable commands

`build.py --output PATH` compiles only `compact.cpp` with portable C++20 flags.
The build receipt binds both sources and the binary; no graph library is needed.
`validate.py NEW_DIRECTORY` runs the complete n16 pipeline, forced spill sorting,
decoding of50,469 known flags throughn30, independent physical-rank and sampled
canonical-flag checks, malformed-input tests, resume, and hostile process cleanup.

Each Python phase has `--help`. Mandatory caller SHA pins bind the full index,
native campaign, ordered partition set, and ordered bucket receipts. The
`--seconds` bounds apply to the whole phase. Bucket sorting uses at most2million
88-byte records by default; total native memory is bounded near176MB plus streams.
The explicit disk bounds are checked before sorting and publication.

`cluster.sh SITE RELEASE PHASE CAMPAIGN_SHA ...` verifies the immutable source
snapshot and runs a phase on Engaging or Perlmutter. Partition jobs use their
array index. Run partitions0–7,16–23 on Perlmutter and8–15,24–31 on Engaging after
their respective native lanes complete; transfer immutable Engaging partitions
and original compressed evidence to Perlmutter before collecting the full set.
Use one CPU and at least2GiB per partition, bounded concurrency; no production
job is submitted by these scripts. Bucket jobs also use their array index and
take the complete partition-manifest SHA. Assembly takes that SHA followed by
the ordered bucket-receipt SHA. The wrapper's budgets are55min for partition or
bucket,10min for collect, and3h for final publication.

The independent final audit must explicitly retain trust in the original
source-audited canonicalizer for key/Aut values, while replaying complete range
coverage, exact compact-key union, physical decoding, parent incidence and mass.
