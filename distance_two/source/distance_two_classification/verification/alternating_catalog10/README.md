# Alternating outputs of intrinsic dimension ten

At exact distance two each alternating output of intrinsic dimension ten has a single global Pareto cost triple $(n_{\min},11,11)$. Every realization reduces to a one-check protocol with ten logical rows and an even number of distinct input columns. Its physical matrix consists of a subset of $\mathbb F_2^{10}$, with vanishing constant, linear and quadratic moments. The square-free cubic moments give the output alternating tensor. The final rotation alone requires eleven live rows. [Physical reduction](../alternating_reduction/PROOF.md) and [strict shortening](../alternating_reduction/STRICT_EVEN.md)

We independently determined the global costs for **3,495,854 of the 3,691,212** output classes of intrinsic dimension ten. Each of the other 195,358 classes has minimum input count either 30 or 32. Row indices below are zero-based indices into the published catalog. The small binary tables store one minimum or maximum per catalog row. They also support direct recovery of a physical matrix and schedule. [Exact counts and cost bounds](../../results/alternating10-bounds-engaging-first30/bounds.json), [dataset by Khoruzhii, Gelß and Pokutta](https://doi.org/10.5281/zenodo.20773273)

| Minimum input count | Output classes |
|---:|---:|
| 22 | 8 |
| 24 | 73 |
| 26 | 1,165 |
| 28 | 98,818 |
| 30 | 3,395,534 |
| 32 | 256 |
| 30 or 32 | 195,358 |

## Physical supports and orbit count

For each supplied cubic representative $F$, take the Boolean polynomial whose terms are the complements of its cubic triples and add the supplied correction in $\mathrm{RM}(6,10)$. The support of the resulting function has the required moments. To see this, a monomial summed over all points has odd weight only if it contains all ten variables. Thus every correction monomial of degree at most six has zero pairing with every monomial of degree at most three. Each complementary monomial has a nonzero pairing with precisely its corresponding cubic triple among those test monomials. We evaluated all 1,024 points in each of 3,691,560 records, checked every one of the 176 moment equations, and computed the rank of the contraction map to identify the intrinsic dimension. The laptop and Engaging support-weight files agree byte for byte. [Laptop support check](../../results/alternating10-physical-all/verification.json) and [Engaging support and invariant check](../../results/engaging/cocubic10-e803cb14382055e4/verification.json)

An independent Burnside count gives 3,691,561 orbits of all alternating tensors in ten variables, including zero. The implementation constructs a representative of every rational canonical conjugacy class in $\mathrm{GL}(10,2)$, computes its centralizer order, and row-reduces its exterior-cube action minus the identity over $\mathbb F_2$. Averaging the number of fixed vectors over the group gives the orbit count. The same computation gives 349 orbits in nine variables. A form with a radical is determined by its radical-free quotient up to a change of basis. This gives 3,691,212 orbits of intrinsic dimension exactly ten. [Counts by conjugacy class and dimension](burnside.json) and [counting implementation](count_orbits.py)

## Separating the representatives

For a radical-free representative the supplied invariant constructs a graph on nonzero vectors. Distinct vectors $u,v$ are adjacent if $T(u,v,\cdot)=0$. Its sorted multisets of diagonal entries of the fourth and fifth powers of the adjacency matrix are invariant under changes of basis. The code dispatches on deterministic functions of these multisets. Where an additional invariant is required, it counts incidence intersections of the sets of vectors $x$ for which a given covector belongs to the row space of $T(x,\cdot,\cdot)$. An invertible basis transformation permutes the vectors and covectors and preserves each of these counts.

The exceptional branch selects a point in a space spanned by rank-four contractions. The program computes a number determined by subspace dimensions and incidences of the kernels of these contractions, with that point marked. We independently checked that the 31 rank-four vectors are exactly the nonzero points of a five-dimensional space for each exceptional representative. All 31 choices of marked point give the same answer for that representative. The two representatives give the distinct values 4 and 5. This also checks basis independence for their entire orbits. Every exceptional branch result is either the unsigned encoding of $-1$ or an integer from 0 to 20. The complete Engaging recomputation checked every supplied hash, so all catalog entries that could have used that branch are covered. For a degenerate form the code first passes to its quotient by the radical. [Exceptional-point data](exceptional-points.json), [full recomputation](../../results/engaging/cocubic10-e803cb14382055e4/verification.json) and [reviewed invariant code](source/invariant.h)

The nonzero catalog entries have pairwise distinct recomputed invariant values. Different values certify inequivalence because the relevant computations are invariant under a basis change. The cardinality equals the independent Burnside count minus the zero orbit, establishing exhaustiveness. Equal invariant values can therefore identify an orbit throughout this finite universe.

## Minimum lengths

The through-27 certificate identifies all earlier minima. At length 28, we reconstructed the alternating form from all 835,370 physical matrices in the complete ten-logical-row unit-check stream. This gave 100,063 distinct intrinsic-ten classes at this exact length. Of these, 1,245 also occur at a smaller length and 98,818 occur for the first time at 28. One additional earlier class has a minimum below 28 and no representative in this exact-length projective stream. For every remaining class the minimum is at least 30, since an odd-length witness shortens. A catalog support of size 30 proves equality immediately. A size-32 support leaves the stated 30-or-32 question unless a smaller physical witness is already known. [Certified earlier frontier](../../results/through27-certification.json), [physical ancestry](../projective_stream/n28-q10-audit.json), [full length-28 catalog assignments](../../results/alternating10-physical28/audit.json) and [global bounds](../../results/alternating10-input-bounds/bounds.json)

### Additional explicit 30-input supports

For each of the 546,582 initially unresolved catalog rows, an Engaging search tried up to 48 weight-preserving changes to its supplied 32-point support. Each change takes the symmetric difference with an affine four-flat. The indicator of that flat is the product of six affine equations over $\mathbb F_2$, so all moments through degree three stay fixed. An intersection of eight points preserves weight. An intersection of nine reduces it to 30. The search returned 30,058 distinct improvements. A separate verifier reconstructed the starting functions from their algebraic normal forms, checked every flat and intersection, and directly checked all final moment tensors and physical ranks. These give exact minimum 30 because the length-28 full census excludes every one of these classes. The remaining bounds are unchanged. [Explicit 30-point supports](../../results/alternating10-bounds-flat48/shorter-supports.json), [updated cost table](../../results/alternating10-bounds-flat48/bounds.json) and [replay implementation](refine_flats.py)

A subsequent search excluded immediate reversal of the preceding flat move. Among 1,024 sampled unresolved classes it found 55 additional 30-input realizations. All 55 passed the independent moment and move replay. [Sample](../../results/alternating10-nonbacktrack-pilot/search.json) and [updated minima](../../results/alternating10-bounds-nb-pilot/bounds.json).

A 144-step search recovered 33,629 more distinct minima. A second search also allowed intermediate supports of size 34. Its affine-flat enumerator uses the fact that any seven points in a binary four-flat contain a full affine two-plane. After choosing such a plane, it enumerates the remaining three cosets in the quotient. Independent exhaustive five- and six-dimensional controls checked its enumeration of every flat intersecting a test support in at least seven points. The 256-step calculation and three pilot runs added 81,123 distinct minima. A deeper Perlmutter sample and a direct physical sample contributed another 25,279 minima after overlap. The deeper witnesses were checked against every coefficient of the catalog form. The independently sampled matrices were checked by the complete catalog invariant. [144-step bounds](../../results/alternating10-bounds-nb144/bounds.json), [256-step bounds](../../results/alternating10-bounds-excursion256/bounds.json) and [combined proof](../../results/alternating10-bounds-combined-1258/bounds.json).

A further 100 million sampled self-orthogonal matrices produced 91,778 distinct candidate witnesses. The complete invariant verified all of them, adding 51,137 previously undecided exact minima. Two disjoint targeted searches with up to 4,096 moves added another 37,698 exact minima after overlap with the random sample. Each targeted witness was checked against every physical moment. [Random physical sample](../../results/alternating10-bounds-random100m/bounds.json) and [targeted searches](../../results/alternating10-bounds-deep-engaging/bounds.json).

A third targeted range produced 27,412 matrices. Direct reconstruction verified the tensor coefficients of every matrix and fixed another 18,923 minima at 30 inputs. This leaves 268,735 classes bounded to 30 or 32 and 3,422,477 with exact global minimum. An independent approach now enumerates hyperplane restrictions of physical eleven-logical-row parents. [Updated minima](../../results/alternating10-bounds-deep012/bounds.json), [hyperplane coverage proof and controls](HYPERPLANE_RESTRICTIONS.md).

The first physical restriction pilot examined 134,115,346 hyperplanes in 65,518 eleven-row flags. Of these, 109,309,402 were projective and 107,785,588 gave a tensor of intrinsic dimension ten. Independent physical checks fixed 9,633 more minima at 30 inputs, bringing the exact count to 3,432,110 and leaving 259,102 open. Every reported witness was also traced to its individual source block. [Updated minima](../../results/alternating10-bounds-restriction-pilot/bounds.json) and [source and coverage audit](../../results/restriction10-physical30-pilot-parents/coverage.json).

The final targeted range contributed 15,841 more minima after comparing with all three pilot intervals. Direct moment checks verified 27,332 reported supports. There are now 3,447,951 exact global minima and 243,261 classes bounded to 30 or 32 inputs. [Combined bounds](../../results/alternating10-bounds-deep-all4/bounds.json).

A hyperplane restriction proves the first 256 exact minima of 32. Every one of these outputs contains the nine-dimensional catalog form 53. Its certified minimum of 32 also bounds every extension from below. Each ten-dimensional catalog representative comes with a matching physical support of length 32. [Restriction proof](MARKED_EXTENSIONS.md), [explicit embeddings](../../results/extension10-form53-physical/explicit-embeddings.json) and [example matrix and schedule](../../results/extension10-form53-physical/witness447.json).

Two more independent samples of 100 million draws each yielded 11,032 and 8,389 further exact minima at 30 inputs after overlap. All 22,021 within-sample hits were checked as physical matrices and matched to their catalog invariant. [First sample](../../results/alternating10-bounds-random6100/bounds.json) and [second sample](../../results/alternating10-bounds-random6200/bounds.json).

The next batch covered 2,315,859 distinct physical eleven-row parents and 4,740,563,373 hyperplane occurrences. The verified selection reduced these to 19,811,968 projective representatives. There were 2,867 distinct target outputs. After comparison with the newer physical sample, 2,275 were new exact minima at length 30. [Parent coverage](../../results/restriction10-additional30-pilots/restriction-coverage.json) and [updated exact costs](../../results/alternating10-bounds-additional-pilots/bounds.json).

Two further physical samples yielded 6,164 and 4,891 new exact length-30 minima after independent checks and removal of overlaps. [First sample](../../results/alternating10-bounds-random6400/bounds.json) and [second sample](../../results/alternating10-bounds-random6300/bounds.json).

## Reproduction

The following commands run from the distance-two project. The published data are cached locally. The full support-and-hash command may run on a compute node or the laptop. Use the project Python environment, a C++20 compiler and fresh output directories. The sector program reads the stored production results for the laptop support check and physical scan and compares against the separately supplied full hash verification.

```sh
q=verification/alternating_catalog10
python -B "$q/fetch.py"
python -B "$q/count_orbits.py" results/replay-ten-burnside.json
python -B "$q/exceptions.py" results/replay-ten-exceptions.json
python -B "$q/check_arrays.py" "$q" results/replay-ten-full-catalog --workers 3 --hashes
python -B "$q/physical28.py" results/replay-ten-physical28 --workers 3
python -B "$q/sector.py" results/replay-ten-bounds --full-catalog-audit results/replay-ten-full-catalog/verification.json
python -B "$q/witness.py" results/replay-ten-bounds 348 results/replay-ten-entry348.json
```

The witness command selects a certified earlier matrix, a length-28 census representative, or a catalog support according to the bound data. It replays the output invariant and constructs a schedule of width eleven. Its output records the minimum-length interval and achieved cost separately.

To reproduce the updated table from the archived search histories and extract one improved matrix, run the following.

```sh
python -B "$q/refine_flats.py" results/alternating10-input-bounds results/replay-ten-refined results/alternating10-flat-pilot-walk results/engaging/ten-flat-walk-ef04ba25e74a6a49
python -B "$q/witness.py" results/replay-ten-refined 319041 results/replay-ten-entry319041.json
```

A subsequent sample of 400 million draws on Perlmutter supplied physical matrices for 11,985 additional catalog classes with minimum 30. The remaining 198,269 candidates form the fixed target set for the exhaustive length-30 hyperplane scan. [Sample and verified bounds](../../results/alternating10-bounds-pm62918485/bounds.json), [target manifest](../../results/alternating10-targets-pm62918485/manifest.json), [hyperplane coverage proof](HYPERPLANE_RESTRICTIONS.md)

The first 30 Engaging restriction parts covered 15,728,640 physical parents and proved minimum 30 for 2,911 additional classes. The full scan uses the same original 198,269 targets so that every scanned interval can be combined and checked against the same set. [Audited partial scan](../../results/restriction30-engaging-first30-audited/search.json), [physical support refinements](../../results/alternating10-bounds-engaging-first30/bounds.json)
