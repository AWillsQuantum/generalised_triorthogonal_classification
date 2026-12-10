# Bounded external projective union

The immutable native range outputs are partitioned by CRC32 of the complete
big-endian canonical key. Equal keys always enter the same bucket. Every native
record is retained in ascending global parent range and native record order.
No hash is used as an equality test and no scientific state is pruned.

Partitioning verifies the pinned complete parent index, original native input
contracts and hashes, gap-free coverage, exact orbit weights and every footer's
independently indexed admissible incidence. The partition is committed by an
atomic directory rename. It uses at most the configured spool budget and leaves
all native evidence unchanged. A resumed partition checks all immutable bucket
hashes; incomplete temporary partitions are removed under the phase lock.

Each bucket is deduplicated on checked node-local disk. Exact key comparison
selects its earliest source occurrence, conflicting weights fail, and every
unique physical matrix is checked by the reviewed native validator. Zero-output
flags remain in the ledger. A resumed bucket is rebuilt from immutable source
rows and compared before it is accepted, preventing coherent derived-cache
changes. A bucket receives its own independently supplied partition hash.

The final ordered heap merge checks all bucket output hashes, exact counts and
weights, restores global unsigned-vector key order, and checks the complete
projective mass against parent incidence. Assembly requires an externally
pinned hash of the ordered completed bucket receipts. The resulting ordinary
projective proof binds the index, all original native parts, partition and
bucket receipts, sources, and physical validator. It does not invent a full
isotropic census. Independent streamed ancestry verification is still required
before downstream coverage certification.

Run `pipeline.py --help` for the three phases. Use at most eight simultaneous
bucket jobs after jointly reserving the sum of their largest local disk bounds;
per-bucket checks alone cannot reserve shared node capacity. The initial q9
partition uses64 buckets and a220GiB spool ceiling. The n16 normal, zero-output,
and empty controls and the full n26q9 level are byte-identical to the original
producer. Deadline and parent-only SIGTERM tests kill a signal-resistant native
grandchild, leave no completed partial receipt, and resume exactly.
