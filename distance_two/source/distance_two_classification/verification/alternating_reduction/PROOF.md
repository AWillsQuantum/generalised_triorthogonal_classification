# Minimum footprint for each alternating output

Fix exact distance two. Write $T(x,y,z)=\sum_j x_jy_jz_j$ over $\mathbb F_2$ on the physical logical row space. Suppose its nonzero intrinsic output is alternating, and let $q$ be its dimension after quotienting by the radical. Every such protocol with $n$ inputs, $k$ physical logical rows and $r$ check rows gives another projective protocol with the same intrinsic output and

$$
n'\le 2\lfloor n/2\rfloor,\qquad N'=w'=q+1.
$$

**Construction.** Choose $q$ logical rows $x_1,\ldots,x_q$ whose classes form a basis modulo the radical. Their restriction carries the original intrinsic tensor in this basis. Alternation gives $\sum_j x_{a,j}x_{b,j}=0$ for every $a,b$, including $a=b$.

When $n$ is odd, select a physical column $j$. Full check support supplies an original check row $h$ with $h_j=1$. Replace $x_a$ by $x_a+x_{a,j}h$. The mixed triple moments with any original check vanish, including coincident arguments, so these replacements preserve every component of the trilinear tensor. Every selected logical row now vanishes at $j$. Deleting that coordinate preserves the tensor and leaves even length. For even $n$, keep the selected rows at their original length.

Use the all-ones row as the sole check. Remove pairs of identical logical columns until each remaining logical column is distinct. Each removed pair contributes zero to every moment over $\mathbb F_2$. The length remains even, the unit check has even weight, and its mixed moments with the logical rows vanish by alternation. Thus the new matrix satisfies the check constraints and its columns are projective.

The selected logical rows remain independent because a linear relation would put its coefficient vector in the radical of the intrinsic tensor. If a nonzero logical combination were equal to the unit, contracting that combination into the tensor would give the pair moments, all zero. This too contradicts the trivial radical. Nonzero tensor and even length together imply that at least two distinct columns remain. The new check detects every single input error, and any two different columns have equal check syndrome and different logical labels. Its distance is exactly two.

**Costs.** In the compressed-width formula, the final rotation has full prefix rank $N=k+r$ and suffix check rank one. Its live width is $N+1-r=k+1$. Hence any ordering of the original matrix has peak at least $k+1$. For the constructed matrix this lower bound is $q+1=N'$, which its ordinary uncompressed execution attains. Since $q\le k$ and $r\ge1$, its input count, row count and width are all at most those of the original.

**Consequence.** A realization with $n$ odd, $r>1$, or $k>q$ is strictly dominated for its alternating output. Every Pareto cost triple for that output has one check, exactly $q$ logical rows, and the minimum even input length supporting the output. For a fixed alternating class there is therefore exactly one Pareto cost triple within any cutoff where it occurs. A frontier can apply this result once it includes all smaller lengths and all qualifying unit-check tasks. An isolated odd-length table still reports its candidates when the comparison is confined to that single length.

The construction uses alternation and full check support. Degenerate candidates with nonalternating intrinsic tensor remain in the search.
