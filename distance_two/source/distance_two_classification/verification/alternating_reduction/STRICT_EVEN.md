# Shorter witnesses at even length

Suppose a nonzero alternating output of intrinsic dimension $q$ occurs at even length $n$. If the original protocol has more than one check or more than $q$ physical logical rows, the construction in [the unit-check reduction](PROOF.md) can always achieve $n'\le n-2$.

If $r>1$, the check space contains a nonconstant physical row $z$, since the constant vectors span a space of dimension one. Adding $z$ to a logical row preserves all its tensor coefficients by the mixed check moment constraints. If $r=1$, full support forces the check to be the all-ones row. In this case $k>q$ supplies a nonzero logical radical vector. Its physical representative $z$ is nonconstant because the logical rows are independent modulo the unit check. Adding it to a selected logical row preserves all the tensor coefficients because contraction with this radical vector vanishes.

Choose positions $i,j$ where $z_i\ne z_j$. For each of the $q$ selected rows whose bits at $i,j$ differ, add $z$. In the matrix with the new unit check the two columns are now equal. Cancel this pair, then cancel any other pairs of equal columns. The preceding proof verifies the intrinsic output, full rank, projectivity, exact distance two and $N'=w'=q+1$.

Thus at even length $n$, the earlier lengths through $n-2$ dominate every such alternating candidate. At odd length the bound from the original construction is $n'\le n-1$. For example, the certified through-27 frontier suffices to exclude every degenerate unit-check flag at length 28, irrespective of the work remaining on other length-28 tasks.
