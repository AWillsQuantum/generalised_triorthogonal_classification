# Recovering alternating ten-dimensional outputs from eleven-logical-row flags

For a unit-check protocol write $S$ for the physical span of the all-ones vector $u$ and ten independent even logical rows. The dot product vanishes on $S$. Projectivity means that the thirty coordinates have distinct column labels in a matrix for $S$. The same construction applies to the shorter even lengths in the tests below.

## Covering all children

At length 30 the even-weight vectors modulo $u$ form a nondegenerate symplectic space of dimension 28. The image $U=S/\langle u\rangle$ has dimension ten. The quotient $U^\perp/U$ has dimension eight, so every such child has 255 isotropic one-dimensional extensions. Adding a logical row preserves distinct columns, full support and the nonzero tensor on the original logical rows. Each extended parent belongs to the projective eleven-logical-row census. For lengths 26 and 28 the analogous quotient has dimension four and six respectively.

Conversely, let $R$ be such a parent and fix logical rows $r_0,\ldots,r_{10}$. Every physical child containing $u$ is determined by one of the 2,047 nonzero linear functionals $a$ on $R/\langle u\rangle$. Its logical rows have coefficient vectors in $\ker a$. Two parent columns with labels $p_i,p_j\in\mathbb F_2^{11}$ coincide in the child exactly when $p_i+p_j=a$. Removing those normals gives all projective children. Contraction of the trilinear form identifies its intrinsic dimension. The independently replayed ten-variable catalog invariant identifies every intrinsic-ten output up to change of basis.

## Selecting extensions by weight-four words

For each child define

$$
D(S)=\{y\in S^\perp\setminus S:\operatorname{wt}(y)=4\}.
$$

For every $y\in D(S)$, $R_y=S+\langle y\rangle$ is an admissible parent. If $D(S)$ is empty, retain the child in every parent. Otherwise give each $y$ the signature $(c_3,c_2,c_1)$, where $c_j$ counts the other words of $D(S)$ whose support meets that of $y$ in $j$ positions. Retain $S$ in parent $R$ whenever $R\setminus S$ contains a word with lexicographically minimum signature. Retain every tie. This covers each physical child because a minimizing word has its parent $R_y$ in the census. Coordinate permutations preserve the construction, so one representative from each parent orbit suffices.

For implementation, record the eleven-bit syndrome of each four-coordinate mask against the parent rows. The condition for a mask to lie in the child dual is that its syndrome belongs to $\{0,a\}$. A mask with a nonzero syndrome lies outside $R$. For each weight-four mask in $R$, store its logical coefficients modulo $u$. Such a mask belongs to $S$ exactly when the dot product of those coefficients with $a$ is zero. These tests construct $D(S)$ and identify the eligible marks in $R\setminus S$.

## Verification and scope

At length 26 the unrestricted implementation enumerated all 1,226,153 hyperplanes of all 599 parents. An independent physical program confirmed the 1,056,170 admissible incidences. The separate weight-four implementation retained 294,377. Both recovered precisely the same 1,242 intrinsic-ten outputs as the independent enumeration of 4,589 nondegenerate physical flags with ten logical rows. A separate executable reconstructed each representative's output tensor. [Unrestricted audit](../../results/restriction10-control26/audit.json) and [selected audit](../../results/restriction10-selected26/audit.json).

At length 30 an occurrence gives a physical witness immediately. To exclude a target at length 30 by restriction requires an independently complete eleven-logical-row census and full interval coverage of that census. The [strict shortening theorem](../alternating_reduction/STRICT_EVEN.md) accounts for realizations with other check ranks or extra logical rows. For targets already bounded to lengths 30 or 32, exclusion at 30 fixes the minimum at 32. The sample-parent jobs establish positive witnesses only.

The [literal mask test](../../results/restriction10-selected26/signature-control.json) compared 384 decisions with direct physical-coordinate enumeration at lengths 26, 28 and 30, including permutations, changes of row basis and addition of the unit row.

An entire parent can be removed when its dual contains a weight-four word and the parent contains none. The dual word belongs to the mark set of every child. No minimum mark can belong to the parent. A repeated unordered pair sum among distinct column labels detects a dual weight-four word, and Gray-code enumeration of both unit cosets detects a parent weight-four word. On the complete length-28 parent census this excluded 9,946 of 96,825 parents. On the length-30 sample it excluded 19,216 of 65,518. [Independent literal and unrestricted-selector controls](../../results/restriction10-whole-parent-control/audit.json).

The full length-28 control uses all 96,825 eleven-logical-row parent orbits across Perlmutter and Engaging. Of 198,200,775 hyperplanes, 165,771,207 are projective. The selection retains 20,369,122, of which 20,227,258 have intrinsic dimension ten. Their union gives exactly the 100,063 classes from the independent direct enumeration of 835,370 ten-logical-row physical flags. Every observed class was included in the comparison, including hashes outside the worker's individual witness target. [Complete length-28 control](../../results/restriction10-selected28/audit.json).

## Physical permutations from parent words of weight four

Let a word of the parent have support $\{i,j,k,l\}$. Since the parent is self-orthogonal, every parent vector has even parity there. The coordinate permutation $(ij)(kl)$ therefore sends a parent vector $v$ to $v+(v_i+v_j)y$, where $y$ is the weight-four word. This preserves the parent and fixes its unit check. The other pairings give two additional permutations. Two pairings generate the full four-element group on that support.

Write $c$ for the logical coefficient vector of $y$ modulo the unit, and $p_i$ for the parent column label. On hyperplane normals the first permutation acts by $a\mapsto a+(a\cdot c)(p_i+p_j)$. Generate these actions for every weight-four parent word and keep the least normal in each orbit. Every orbit consists of physically equivalent hyperplanes of the same parent. Projectivity, the weight-four selection predicate, and the intrinsic output class are constant within each orbit. A representative therefore suffices when counting output classes. The resulting incidence counts count selected representatives of these local orbits.

All 599 length-26 parents gave exactly the same 1,242 classes as the independent direct child census. The number of selected normals fell from 294,377 to 10,063, of which 9,966 had intrinsic dimension ten. A separate implementation acts by swapping the actual coordinates of the physical matrix. [Local orbit and witness audit](../../results/restriction10-orbits26/audit.json).

At length 28 the same permutation rule retained 1,727,930 normals among 165,771,207 projective incidences on 96,825 parents. Of these, 1,723,909 gave an intrinsic-ten tensor. Their union again equals all 100,063 classes in the independent ten-logical-row enumeration. [Complete length-28 comparison](../../results/restriction10-orbits28/audit.json).

A full physical automorphism calculation on 768 sampled length-30 parents reduced the selected normal count from 6,615 to 5,976. The simpler subgroup supplied the production scans in the two-million-parent pilot. At length 26 the corresponding exhaustive comparison gave 10,063 and 6,001 selected normals. [Measured comparison](../../results/restriction10-orbits26/full-group-benchmark.json).

The two original length-30 native pilot campaigns contain 2,381,377 distinct canonical parent keys. After removing all 65,518 parents of the earlier unrestricted scan, 2,315,859 remain. Their exact key list can be joined to the first 56 bytes of each 72-byte full-census compact record. A second pass over every source archive reproduced the physical rows in every bucket. All 1,024 records from the separate compact-decoder pilot matched the key list and its physical encoding. For a sample of 64, the restricted class sets from the decoded canonical representative and the original physical matrix agreed for each individual parent. [Key index and source digests](../../results/restriction10-additional30-pilots/canonical-key-audit.json) and [representative comparison](../../results/restriction10-additional30-pilots/canonical-restriction-control.json).
