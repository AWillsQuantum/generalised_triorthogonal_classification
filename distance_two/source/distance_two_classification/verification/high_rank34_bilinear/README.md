# Check ranks eight and nine at length 34

The [physical census](../../results/check-shorten34-r8-r9/admission.json) supplies all check spaces in both ranks. For full-support checks the physical row count is at most 17, so the intrinsic output dimension is at most nine at rank eight and eight at rank nine. Every alternating output in those dimensions has an earlier witness with both footprints equal to the universal minimum. [Rank bound](../../analysis/SHORTENED_CHECKS.md), [alternating outputs through dimension eight](../alternating_mass/audit-through8.json) and [dimension nine](../../results/alternating-nine-global-pareto.json).

Let \(V=(H*H)^\perp\), where the product denotes the span of componentwise products. The scan solves for \(h\in H\) such that \(\langle (1+h)x,y\rangle=0\) for all \(x,y\in V\). This identity and the mixed-triple constraints force the output tensor to alternate. The scan checks the identity on a basis of \(V/H\) because it already vanishes on \(H\times V\). A separate program constructs the entire kernel using dependencies between the columns of the check-product matrix, and tests the supplied coefficient on that kernel. It tries every possible coefficient for every reported negative. Each coefficient occupies two bytes in big-endian order, indexed by the corresponding check census. Values 65535 and 65534 mark ineligible and unresolved checks.

The bilinear identity covers all 1,791,838 eligible rank-nine check spaces and 12,624,008 of the 12,624,216 at rank eight. For 171 of the other 208, two complete columns necessarily coincide for every possible logical space. For the remaining 37, a labelled enumeration constructs every reduced basis of a common isotropic logical subspace in increasing pivot order. A branch can be dropped as soon as two currently coincident columns cannot be separated by any admissible future row. The counts agree at every dimension and every check space with a second enumeration using coordinate automorphisms.

The 11,928 labelled projective spaces give 61 physical orbits and seven output classes. For each labelled space the verifier replays an invertible change of logical basis to the earlier output, the earlier protocol's schedule, and a lower bound on the original width. At the first column where the prefix has full rank, the preceding prefix has an annihilating nonzero row combination. Its support lies entirely in the inclusive suffix. The original width is therefore at least the logical dimension plus the smallest check-syndrome rank of the support of any nonzero physical row combination. All seven earlier witnesses meet or improve this bound. [Result and witnesses](../../results/high-rank34-bilinear/certificate.json).

Run from the classification directory with the project Python environment and native library path. The canonical check arrays are in the catalogue named above.

```sh
q=verification/high_rank34_bilinear
c=results/check-shorten34-r8-r9
r=results/high-rank34-bilinear
clang++ -std=c++20 -O3 "$q/scan.cpp" -o "$q/scan"
clang++ -std=c++20 -O3 "$q/replay.cpp" -o "$q/replay"
"$q/scan" 8 "$c/rank-08-classes-u64be.bin" 0 12897198 "$r/rank-08-coefficients-u16be.bin"
"$q/scan" 9 "$c/rank-09-classes-u64be.bin" 0 1799373 "$r/rank-09-coefficients-u16be.bin"
for k in 8 9; do
  "$q/replay" "$k" "$c/rank-0$k-classes-u64be.bin" "$r/rank-0$k-coefficients-u16be.bin" > "$r/replay-r$k.json"
done
python -B "$q/extract.py"
python -B "$q/residual.py" build
python -B "$q/residual.py" enumerate
python -B "$q/labelled.py"
python -B "$q/certify.py"
```
