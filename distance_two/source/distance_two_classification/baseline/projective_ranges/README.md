# Indexed projective native ranges

This package indexes every record in a complete projective parent ledger,
including zero-output parents, and runs selected native ranges with bounded
memory. It leaves the reviewed producer and its native receipt identity intact.
There is no new canonicalization or scientific pruning.

`index.py` checks the parent proof and immutable range evidence, streams the full
ledger in canonical order, verifies every physical matrix with the pinned native
validator, and checks the exact projective mass. Each 64-parent entry contains
byte offsets, byte and payload hashes, orbit mass and independently counted
hyperplane incidence. Physical validation is batched in 8192-parent blocks.

`run.py` requires an externally supplied index hash. Selected bytes and payloads
are checked before use. The finite executor keeps at most twice its worker count
in flight. `--shards S --shard I` assigns global range IDs modulo S, and
`--pilot-ranges P` selects evenly spaced range IDs before the modulo split.
The native chunk receipts are byte-compatible with the original producer's
contract; pilots and individual shards explicitly claim selected ranges only.
No final child ledger or completeness certificate is created here.

Index and run are separate Slurm jobs, so the index's produced hash is pinned in
the native submission. `cluster.sbatch SITE SNAPSHOT index` builds the n28/q10
parent index. `cluster.sbatch SITE SNAPSHOT native INDEX_SHA SHARDS SHARD WORKERS
PILOT_RANGES` runs a finite 480-second native pilot. Zero pilot ranges selects
the full shard and should only be used after an explicit resource assessment.

The wrapper supports both cluster layouts. Cross-cluster chunks require the
same native binary/build identity; otherwise retain separate campaigns and
perform the existing exact overlap audit. The initial deployment is a small
Engaging pilot, not a commitment to the full q9 domain.

Independent streamed recursive ancestry verification and the final gap-free
child merge remain separate required steps before scientific publication.
