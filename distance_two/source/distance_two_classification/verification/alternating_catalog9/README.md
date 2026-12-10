# Nine-dimensional alternating output classes

A projective unit-check protocol with nine logical rows specifies a set of distinct points in the binary vector space of dimension nine. Every point is one physical input column. The unit and mixed check constraints say that the constant, coordinate and coordinate-pair moments of this set all vanish. The degree-three moments are its output tensor. Conversely, a set with those moments and a radical-free tensor gives a full-rank matrix of this form. Each pair of inputs has the same unit-check syndrome, and projectivity separates their logical columns, so the matrix has exact distance two. Its full row count and optimal compressed width are ten.

The pinned support data are from the RM(5,9) covering-radius calculation. We parse the support blocks, check the moments directly, and convert the matrices to this project's original output IDs using the audited native canonicalizer. Each new class receives an explicit basis, a physical matrix, and an executable schedule. The faithful automorphism graphs and independent Schreier closure certify the additional orbit sizes. Summing orbit sizes, including the previously verified lower-dimensional radical lifts, gives exactly $2^{84}$. This proves all 317 intrinsic-dimension-nine classes have been accounted for. [Published construction](https://lemmata.iol.berlin/rm59-upper), [immutable support data](https://github.com/ZIB-IOL/lemmata/blob/3c18a81cda4867849f7e183a3f9a52b51d082cde/lean/Lemmata/RM59/Proof/CertificateData.lean), [original nine-variable catalog](https://langevin.univ-tln.fr/project/cubics/)

For each of the three classes with a catalog witness longer than 28, we computed the ranks of the binary alternating matrices $T(v,\cdot,\cdot)$ for all 511 nonzero vectors $v$. A change of basis permutes those vectors and acts by congruence on their matrices. Thus different histograms prove inequivalence. For each of the three target histograms, only its own representative attains it in the exhaustive catalog. Two implementations tested the length-28 matrices. The Engaging run used Gaussian elimination and Gray-code traversal on the 64 source buckets. The laptop used symplectic elimination and binary traversal on the ordered raw census. Both found zero matches. The raw-enumeration and output certificates have separate scopes.

To reproduce the local portions, use the project Python environment and its native library path. Run from the distance-two directory. Use fresh output paths.

```sh
q9=verification/alternating_catalog9
c++ -O3 -std=c++20 "$q9/scan_ranks.cpp" -o "$q9/scan-ranks"
c++ -O3 -std=c++20 "$q9/check_spectra.cpp" -o "$q9/check-spectra"
python -B "$q9/verify_catalog.py" results/nine-universe-replay.json --workers 3
python -B "$q9/controls.py" results/nine-spectrum-control-replay.json
python -B "$q9/audit_scan.py" results/nine-complete-scan-replay.json --workers 4
```

The second and third commands that invoke Python check the published local catalog and cluster receipts. The pinned cluster source snapshot is `staging/catalog9-c12b1573c5b72286`. The [catalog](universe.json) records the support indices, matrices, mass and stable output identities. The [independent scan](independent-raw-scan.json) binds the input ledger and both rank computations.

### An exact minimum of 32 inputs

Catalog entry 53 has exactly one Pareto triple, $(32,10,10)$, even when the input length is unrestricted. For a subset of the 512 points of $\mathbb F_2^9$, write $s$ for its binary indicator. Its physical input count is its Hamming weight. The check constraints specify the pairings of $s$ with every monomial of degree at most two. The output tensor specifies the remaining square-free degree-three pairings. Changing the logical basis permutes the 512 points and preserves weight. Once the tensor basis is fixed, indicators with those same moments form one coset of $\mathrm{RM}(3,9)^\perp=\mathrm{RM}(5,9)$.

The published nine-variable MinRank certificate proves lower bound 32 in one such coset. We recompiled its source, reran the exhaustive calculation, and extracted its actual defining polynomial. The [basis certificate](form53-lower-bound.json) sends its moment tensor and the entry-53 tensor to identical coordinates. The entry-53 support in the [catalog](universe.json) gives the matching upper bound and a physical schedule with ten live rows. The [alternating-output reduction](../alternating_reduction/PROOF.md) sends any exact-distance-two realization of this output to the unit-check model without increasing any of the three costs. Together these results prove the minimum for all realizations. [Published lower-bound result](https://lemmata.iol.berlin/cocubic-covering/), [pinned certificate implementation](https://github.com/khoruzhii/bcf10/blob/27825355eb9b8e6f1a5553b98fc063f29a8f47e1/exp/lb_lvl6.cpp)

```sh
q9=verification/alternating_catalog9
c++ -std=c++20 -O3 "$q9/source/lb_lvl6.cpp" -o "$q9/lb-lvl6"
python -B "$q9/lower_bound.py" results/form53-lower-bound-replay.json
```

The complete ancestry replay recovered 1,399,700 nonzero physical orbits from 314,950,649 occurrences. Combining it with the two negative spectrum scans certifies the global minima for all 317 classes. Two first occur at 30 inputs and one first occurs at 32 inputs. [Ancestry audit](../projective_stream/n28-q9-audit.json) and [global output table with physical witnesses](../../results/alternating-nine-global-pareto.json).
