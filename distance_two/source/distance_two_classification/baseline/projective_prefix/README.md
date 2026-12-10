# Unit-check projective-feasibility pruning experiment

This is a separate, nonproduction worker and namespace. It changes no active
snapshot, adapter, merger, result campaign or cluster job. The CLI supports even
8<=n<=28, one check equal to the unit vector, and maximum logical dimension<=13.
Unsupported inputs are rejected. Classification below n8 is covered by the
existing minimum-check-weight proof, not by this experiment.

For unit H, R=H+U is self-orthogonal. If R contains e_i+e_j, every isotropic
extension R' containing R is contained in R-perp. Thus every row of R' has equal
i,j coordinates, and its complete physical columns collide. Such a state can
never lead to a projective protocol. Conversely a state without weight two has
no ancestor containing weight two. In particular every hyperplane parent of a
retained child is retained, so the existing canonical-parent minimum remains
valid. The obstruction is invariant under coordinate permutations; exact
extension-orbit generation, marked-code automorphisms and orbit weights remain
valid. No test of tensor nondegeneracy or of current projectivity is introduced.
Nonprojective or zero-output predecessors without this obstruction remain.

The complete prefix implementation previously had no such intermediate prune.
The old raw worker tested physical column uniqueness only when emitting outputs.
The new implementation precomputes forbidden extension cosets for each parent R:
for each pair of equal parent columns, reduce e_i+e_j modulo R. An admissible
extension introduces weight two exactly when its reduced physical row belongs
to this set. Pairs of unequal parent columns cannot be orthogonal to R and
therefore cannot occur in an isotropic child. Testing one extension-orbit
representative is sufficient because this property is parent-invariant. Rejected
children never undergo the more expensive parent-invariant/canonical graph work.

## Census semantics

Candidate records retain the old `raw_candidate` schema. Terminal records use
`kind=projective_census`, `schema=d2-projective-feasible-census-v1`, and
`mode=projective-orbits`. They cannot be mistaken for the old complete isotropic
census. The existing staged adapter rejects this terminal record and publishes
no full-census receipt; this behavior is tested in `schema-scope-checks.json`.

| Field | Exact meaning |
| --- | --- |
| `retained_representatives` | All orbit representatives with no weight-two word |
| `weighted_retained_subspaces` | Exact sum of their full support-group orbit sizes |
| `projective_representatives`, `weighted_projective` | Complete projective orbit census, including zero outputs |
| `nonzero_representatives`, `weighted_nonzero` | Complete nonzero projective protocol census |
| `full_isotropic_orbit_count` | `null`: deliberately not computed by this traversal |
| `pruned_extension_orbit_attempts_cumulative` | Number of rejected extension-orbit attempts across processed parents; may involve duplicate child orbits, and is not a discarded-orbit census |
| `analytic_full_weighted_isotropic_subspaces` | Independent closed-form full symplectic count, not an enumeration claim |

For the last field, the even-weight space modulo the unit vector is symplectic
of dimension 2m=n-2. Its number of q-dimensional totally isotropic subspaces is

    product(i=0..q-1, 2^(2m-i)-2^i) / product(i=0..q-1, 2^q-2^i),

or zero for q>m. Numerator, denominator, divisibility and quotient use GMP exact
integers. This independently supplied full weighted count does not imply that
the omitted full orbit representatives were enumerated.

## Validation and timing

`audit-retained-through16.json` compares every retained marked-code orbit and
exact orbit weight against an independent weight-two filter applied to the full
enumeration. This covers five unit-check spaces n8..16, 60 callback levels across
one and three threads, and 222 full orbits before filtering.

`regression-through24.json` covers every even n8..24 and all feasible logical
dimensions. All projective/nonzero counts and 1,535 nonzero candidate orbits match
the complete unpruned enumeration. Independent original-graph keys compare flags;
in fact every emitted candidate record is also byte-identical. Analytic full
weighted counts match all complete unpruned censuses. These checks include zero
output projective states and nonprojective predecessors.

| Unit-check prefix | Unpruned marked-layer CPU | Pruned CPU | Nonzero candidates |
| --- | ---: | ---: | ---: |
| n22, through q10 | 4.88 s | 3.28 s | 125 |
| n24, through q11 | 90.84 s | 71.41 s | 1,357 |

These are local exploratory timings. n22/n24 unpruned times and complete ledgers
were reused from the earlier recorded experiment, so the timing comparison is not
a repeated same-session benchmark. The n24 improvement is about 21%; it does not
remove the underlying classification growth. At n24,q11, 30 retained orbits
replace 55 full isotropic orbits; the receipts explicitly distinguish those
quantities rather than inventing a full orbit census.

Local reproduction uses `prepare.py`, then `build.py`, then `regression.py`.
The builder reuses the reviewed local production build manifest/dependencies.
`audit.cpp` links both namespace variants and checks retained-domain equality.
Use the existing local GMP dynamic-library path when running the binaries.

Production adoption would require a separately reviewed adapter/certification
schema which accepts completeness of the *projective* domain by this hereditary
proof. Do not rename retained totals into old isotropic-count fields, use this
worker with the old adapter, or claim a full symplectic orbit enumeration.
