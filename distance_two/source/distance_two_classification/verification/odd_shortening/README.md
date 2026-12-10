# Earlier witnesses for the odd-length frontiers

Every isolated Pareto row at lengths 29, 31 and 33 has an exact-distance-two realization using fewer input T states with full and compressed footprints at most those of the odd-length row. These three lengths therefore contribute zero new triples to the cumulative frontier. The result follows from finite constructive certificates and is valid even while some even-length tasks remain in progress. [Complete comparisons](odd-frontier-dominance.json)

| Inputs | Isolated triples | Shortened directly | Matched to another earlier witness |
|---:|---:|---:|---:|
| 29 | 141 | 125 | 16 |
| 31 | 464 | 430 | 34 |
| 33 | 2,253 | 2,153 | 100 |

For direct shortening, choose a column whose check syndrome occurs once and a check row equal to one at that column. Add this check to every other row having a one there and remove the selected check. All surviving rows vanish at the chosen column, which can be deleted. The original mixed triple overlaps vanish, so adding that check preserves every component of the logical output. The finite construction also removes pairs of identical complete columns. Such a pair contributes zero to every parity. It keeps the witness when the resulting matrix has full row rank, full check support, a surviving pair of equal check syndromes, and a schedule attaining the required upper bound. The certificate checks these conditions individually, compares all logical cubic components, and replays the physical schedules.

For the other rows, the certificate gives a full earlier matrix and schedule together with changes of basis that take both matrices to the same output tensor. The verification checks the rank of each basis modulo the tensor radical, the output coefficients, exact distance and all costs. Since the isolated frontier covers all protocols at that length, transitivity extends these strict comparisons to all protocols in the corresponding isolated census. [Length 29](length29.json), [length 31](length31.json), [length 33](length33.json) and [combined certificate](odd-frontier-dominance.json)

Run from the distance-two directory using the project Python environment and the native tensor worker's library path. The final command reads the production projection certificates and independently verifies the additional comparisons.

```sh
for n in 29 31 33
do
  python -B verification/odd_shortening/project.py "$n" "results/replay-shortening-$n.json"
done
python -B verification/odd_shortening/certify.py results/replay-odd-dominance.json --workers 3
```
