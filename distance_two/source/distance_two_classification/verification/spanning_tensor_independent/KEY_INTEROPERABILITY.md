# Exact interoperability of tensor canonicalizations

The mathematical output class is the intrinsic symmetric trilinear tensor up
to GL over F_2, with the repeated-index relations appropriate to CNOT+S output
equivalence. A particular canonical coefficient array is a representation of
that class. The existing lexicographic, pair-graph and line-graph conventions
and a new spanning-graph convention may select different arrays for the same
class. They therefore need explicit normalization before shared Pareto grouping.

## One versioned normalization rule

Fix a rule for each intrinsic dimension: exact invariant spanning-set graph,
with a fixed invariant selection cap, followed on invariant failure by a fixed
exact full graph. All choices affecting the branch must depend only on tensor
invariants: whole signature classes, deterministic invariant ordering, fixed
dimension-dependent caps, and invariant span tests. Do not choose a branch from
wall time, memory pressure, input basis, thread count or discovery order.

The result must include the intrinsic dimension, explicit canonical tensor
coefficients, normalization version and an invertible quotient-basis witness.
Independently replay all ordered triples, including repeated indices, from the
source intrinsic coefficient tensor. Validate coefficient count and padding,
the repeated-index relations, and zero radical of the intrinsic input.

Equal explicit coefficient arrays at equal dimension cannot identify inequivalent
tensors: they literally describe the same tensor. The principal mixed-branch
danger is false splitting, since equivalent inputs may acquire different arrays
if branch selection or versions differ. A single invariant dispatch eliminates
that danger. Distinct versions must be normalized together or related by an
explicit total translation; a shared string prefix is insufficient.

Resource failure does not constitute a branch result. If the invariant small
selection fails and the full fallback cannot finish, leave that class unresolved
and the affected coverage incomplete. Do not issue provisional output IDs or
perform final dominance comparisons on an unverified surrogate.

## Preserve legacy identifiers through a total alias table

Inventory every previously published canonical output, including older tables
and certificates, rather than just the current Pareto frontier. For every tuple

    (legacy scheme, intrinsic dimension, canonical coefficient words),

reconstruct the tensor directly and apply the new fixed normalization rule.
Store source identity, new key, explicit basis, replay result, implementation
hashes and the originating publication hashes. This makes the translation
independent of whatever physical protocol happened to witness that output.

Require exact totality over the inventory. If two different legacy IDs map to
the same new key, the basis witnesses prove that they are equivalent. Treat this
as an explicit alias reconciliation/audit finding; do not silently overwrite
one entry. If a single legacy ID translates differently on repeated or changed
bases, stop certification and resolve the inconsistency.

Use the new key internally for classification. A presentation label can remain
the previously published legacy ID whenever the alias map contains exactly one
such ID. If no published ID exists, issue a separately versioned new label. If
several published aliases exist, preserve the complete alias list and choose a
documented stable display label. The internal class key must not depend on
which receipt or publication was encountered first.

## Future old-format receipts

At merge time, read each receipt's intrinsic tensor words and declared legacy
scheme, validate them, and normalize through the same versioned rule. Cache the
translation by the complete source tensor tuple and normalizer identity. This
works for a previously unseen legacy output just as for the published inventory;
the table can grow without changing already assigned mathematical class keys.

Require every merged receipt to have either a verified translation or a verified
native result from that same normalization version. Never combine untranslated
legacy GQ strings with new graph strings as if they were one class namespace.
Keep the original receipt unchanged and record a hash-bound normalization layer.

Physical k, check rank, n, N, w, matrices, multiplicities, distance and schedules
remain exactly as supplied by their independently verified physical protocol.
The intrinsic quotient is only for output equivalence. In particular, removing
radical directions from the tensor does not remove their physical cost.

Reconstructing a tensor directly from its words is preferable to inventing a
physical matrix for normalization. An arbitrary valid q-output tensor can need
more than 64 realization columns even though it has a compact coefficient array;
the physical-mask width limit is unrelated to intrinsic tensor normalization.

## Required migration checks

1. Translate every historical published output and independently replay every
   basis witness. Check that every class previously distinguished stays distinct,
   or record and investigate any exact alias collision.
2. For real old protocols, compare normalization from their physical tensor with
   normalization of their stored legacy words. Test random invertible basis
   changes, radical lifts and nonalternating repeated-index cases.
3. Test tensors on both sides of the invariant cap boundary and confirm that
   basis changes preserve the selected branch and final key.
4. Replay the old certified Pareto frontiers with normalized classes, preserving
   all physical costs. Compare complete class/cost sets, with only the declared
   identifier translation allowed to change.
5. Include realistic intrinsic15 examples, such as the n32 monomial witness and
   the n32 catalogue seeds. A new q15 key scheme has no historical q15 labels to
   preserve, but it still requires a deterministic exact rule and basis replay.

This is a method review. It does not declare an implementation or a migration
complete, and it does not authorize modifying old certificates in place.
