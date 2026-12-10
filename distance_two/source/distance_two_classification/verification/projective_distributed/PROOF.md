# Independent exact composition of sorted physical flag unions

`audit.cpp` reads the existing headerless canonical-key/Aut format. At physical
dimension k, a record consists of4(k+3) big-endian key bytes followed by16 bytes
for the exact automorphism order. No record is identified by a hash.

Every input must be strictly ordered by its complete key. A heap exposes the
least current key of all sources. The checker requires the next claimed output
record to have precisely this key and Aut value, consumes every source occurrence
with that key, and requires their Aut values to agree. It then advances those
sources. Induction on the emitted keys proves equality of the claimed output
with the exact set union. All streams are exhausted; missing, invented,
unordered, repeated, truncated and conflicting records fail. Empty unions are
valid and explicit. All counters have checked uint64 bounds.

Default mode checks this exact union and exact divisibility of each Aut into n!,
and sums each unique orbit weight once in a checked256-bit accumulator. It reports
`physical_checked=false` and does not report an intrinsic-rank census. The
explicit `--physical --ranks fresh.bin` mode independently replays every unique
full reduced row space, unit membership, self-orthogonality, projectivity and
cubic contraction rank. Its physical implementation is the byte-for-byte pinned
independent checker already validated on the original compact representation;
no producer headers or scientific functions are imported. This mode emits one
rank byte for each unique key in the same order. Zero and degenerate outputs
remain in the union and histogram.

There are at most512 input streams, each with a1MiB buffer, and constant additional
space per stream. There is no all-record hash table or unbounded object list.
The accepted n≤32 and k<n/2 bounds imply k≤15, key bytes≤72, n!<2^128 and at most
105 contraction coordinates, which fit the pinned128-bit physical implementation.

For a complete distributed census, the Python authority wrapper must separately
pin the original parent/index proof and show that its component range-ID lists
form the entire original range partition. Every leaf authority must bind actual
native compressed, uncompressed and receipt hashes, the exact conversion of
every native occurrence into sorted records, and this checker's successful
source-to-leaf union replay. Components and the final union then compose by the
same exact set equality. Partial masses must never be added as a global mass:
the final unique union must compute that mass itself. Cross-component Aut
consistency is mandatory and is enforced by the checker.

The native checker proves algebra and exact stream equality, not cryptographic
source authority or canonicalization correctness. Input/output hashes, external
authority pins, original gap-free parent coverage, source/build provenance,
finite deadlines and publication-after-success remain the wrapper's explicit
obligations. The fixed reviewed marked-code canonicalizer and its exact Aut
orders remain the stated upstream trust boundary. This introduces no new
pruning, tensor equivalence rule or completeness assumption.

CLI:

```
audit n k claimed_unique.bin input_sorted.bin... [--physical] [--ranks fresh.bin]
```

`build.py` records all three compiled sources and requires the exact pinned
physical-source SHA. `test.py` compares against independent Python sets, integer
mass sums and highest-pivot contraction ranks on real n16/26/28/30 flags, plus
zero/empty levels and coherent source/claim/Aut/schema faults.
