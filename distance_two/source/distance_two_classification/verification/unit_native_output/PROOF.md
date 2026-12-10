# Exact unit-check output normalization for physical dimension at most 11

This is a separate fixed-record execution layer. It does not replace the
projective physical census and does not itself publish a Pareto frontier.
The production target is length30 with11 physical logical rows. Small even
lengths and smaller dimensions are admitted to permit independent controls.

## Physical scope and the three statuses

The input contains k binary rows of length n and the check is implicitly the
all-ones row. The worker checks full rank k+1, even pairwise intersections
including repeated rows, and distinct logical column labels. Consequently the
mixed triorthogonality conditions hold. The output trilinear form is alternating.
Every pair of different physical columns has zero check syndrome and nonzero
logical syndrome; therefore every nonzero output is an exact-distance-two
protocol with error coefficient binomial(n,2).

The intrinsic dimension is the rank of the contraction map
v -> (T(v,e_a,e_b)) for a<=b. There are at most66 coordinates, so unsigned128
storage is sufficient. The independent checker uses highest-pivot elimination;
the producer uses lowest-pivot elimination.

Status0 means intrinsic dimension q<k; zero output is counted separately.
No intrinsic quotient representative is falsely substituted for the physical
rows. For the intended n30 unit sector, nonzero status0 flags are strictly
dominated through28 by the independently proved forced-pair alternating
reduction: choose a nonconstant radical representative, gauge two columns to
coincide, cancel them, then remove all other duplicate pairs. The resulting
projective unit witness has n'<=28 and N=w=q+1<k+1. Admission must bind that
theorem and the certified lower-length frontier; the normalization receipts
alone make no such Pareto claim.

Status1 means q=k and the original invariant spanning selector requires at
most1024 primal points. Status2 means q=k and it requires more than1024. The
latter is a mathematical invariant branch, not an execution failure. Timeout,
memory exhaustion and invalid physical data leave the interval incomplete.

## Exact equivalence and unchanged IDs

normalize_pinned.cpp is the original normalizer, SHA256
79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc.
The wrapper reproduces its entire selector loop literally, including the
stable-class-count stopping rule before replacement, its256-point early stop,
three refinement rounds and1024-point support threshold. No old key changes.

Every selected color class is GL-invariant, whole classes are selected, and
their union spans the primal space. Pairwise contractions of this spanning
set span the dual because the tensor has zero radical. The colored graph
encodes evaluations and every contraction, including zero and repeated pairs.
Its isomorphisms therefore induce exactly linear tensor equivalences. A basis
extracted in canonical primal order gives an exact key. Equal keys give an
explicit equivalence by composing the returned bases; equivalent tensors have
equal keys. This remains equivalence up to CNOT and S in the established tensor
representation. Alternation separates these outputs from nonalternating ones.

All prior dimension11 IDs must be translated using explicit bases through the
same normalizer, including scoped IDs and legacy graph IDs. Their primary IDs
remain stable. A newly encountered bounded class can use NQ11 plus its complete
four-word key; aliases must be bound in the identity manifest. No truncated
fingerprint is an equality test. A prior unsupported class cannot collide with
a bounded class, since the selector branch is invariant.

For status2, group only by rigorously GL-invariant descriptors, then prove each
tied class using explicit invertible tensor maps or the guarded full graph.
Invariant differences prove inequality; timeout proves nothing. Include every
prior unsupported dimension11 class in this resolution. Finite-sector labels
are permissible only after the whole intended domain and cross-sector reduction
are certified; they must retain an explicit cutoff and alias-extension rule.

## File format and completeness

Input: k big-endian uint32 physical masks per flag. The compact physical producer
orders flags by complete canonical marked keys; its ancestry certificate binds
the input digest, record count and interpretation. A pilot contract is explicitly
different and cannot create a complete-domain plan.

Output header:64 bytes, magic D2UNO11 followed by zero; n,k as uint32;
first,count as uint64; version1 and record size80 as uint32;24 zero bytes.
All integers are big-endian. Each80-byte record contains index:uint64,
status:uint8, intrinsic:uint8, initial-points/selected-points/colors/rounds/
reserved-zero as five uint16 values, four uint64 key words, eleven uint16 basis
masks, then six zero bytes. Unused key/basis/padding bytes must be zero. Key
coefficients have the same interleaved ordering as all earlier artifacts.

A plan divides the entire input into consecutive, nonoverlapping intervals.
Each interval binds the full input, slice digest, external plan pin, compiled
worker and independent checker builds. Its output is published only after
independent physical and forward-basis replay and a second input slice hash.
Final collection must verify every interval exactly once and all status counts;
per-shard receipts claim only their assigned intervals.

## Bounded execution and downstream grouping

The runner queues at most twice the worker count, with one native child per
active worker, an explicit total memory reservation, Linux RLIMIT_AS, a shared
monotonic deadline, a per-native deadline and tracked process groups. Failed
children and resistant grandchildren are terminated; partial files remain
unpublished. Checkpoint replay reruns the independent checker. Externally pinned
plan and build digests close the initial authority boundary. The immutable
range identity is independent of concurrency and job budget.

For the full campaign explicitly request65536-record intervals:7.75MiB of fixed
output and input combined, typically about65 seconds of native work in the
measured sample. Use a600-second native ceiling and a finite job deadline.
This also limits inode use: the rigorous57.1-million-flag lower bound needs
about872 such intervals, or about2616 checkpoint/lock files. Check the actual
final census before deployment and keep the agreed phase file budget.
Reserve3GiB per concurrent process, even though the first1024 sample used94MiB.
Rare slow intervals can be retried with explicitly derivative smaller interval
plans; they cannot be silently treated as unsupported. The CLI's smaller default
chunk and native deadline are intended for pilot controls, so production must
pass these explicit settings.

Global grouping should externally sort exact (four-word-key,physical-index)
records, accumulating multiplicity and minimum index. This needs40 bytes per
bounded occurrence, rather than millions of JSON objects or random SQL writes.
The80-byte normalization evidence remains available to reconstruct the explicit
basis. Width computation does not need to run per flag: every nondegenerate
unit candidate has N=w=k+1, with any column order reconstructing an optimal
schedule. Publication still requires global prior-ID translation, complete
fallback resolution and an independent full coverage and witness audit.

## Current evidence and limitations

The1024 actual n30/k11 sample took about1.05 seconds and94MiB RSS. All keys,
bases and selector statistics agree with the old executable.156 real historical
unsupported examples preserve that branch. Small n16 controls include zero and
nonzero degenerate tensors.128 additional controls combine random GL changes,
unit gauges and coordinate permutations. Integrity, resume, coherent tampering,
deadline and resistant-descendant termination controls pass.

This is a sample throughput measurement, not an upper bound for every graph.
At the sampled rate normalization costs approximately0.28 core-hours per million
flags, plus independent replay, grouping and exceptional-class resolution.
The complete n30/k11 physical file and its audit are not yet available to this
prototype. No complete k11 output-classification claim is made here.
