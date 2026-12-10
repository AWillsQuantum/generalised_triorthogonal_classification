# Exact compressed width for full-support rank-two checks

Let H have rank two and full support, and let R contain H with rank N=k+2.
Use the established inclusive-prefix/inclusive-suffix rotation convention:

    live(j) = rank(R restricted to prefix through j)
            + rank(H restricted to suffix starting at j) - 2.

Partition columns into their nonzero H-syndrome fibres. Then

    w = N-1  if R has a nonzero word supported inside any one fibre;
    w = N    otherwise.

The support condition is equivalent to rank(R restricted outside F)<N.
It requires three or fewer small binary rank calculations.

For sufficiency, order every column outside a successful fibre F first and
then the columns in F. Before entering F, a nonzero R word supported in F
is in the prefix-restriction kernel, so prefix rank is at most N-1. The suffix
check rank is at most two. Within F the suffix check rank is one, so width is
again at most N-1. The last rotation has width N+1-2=k+1=N-1, proving equality.

For necessity, take any order, let F be the syndrome fibre of its final
column, and consider the last rotation outside F. This exists because H has
rank two. Its inclusive suffix contains two different nonzero rank-two
syndromes and therefore has check rank two. A peak at most N-1 forces the
inclusive prefix to have rank at most N-1. Its nonzero kernel word belongs
to R and is supported in the remaining columns of F. If no fibre has such
a word, every order has width at least N; the trivial upper bound is N.

This theorem uses full support and rank(H)=2. It does not require a unit check,
projectivity or alternation. Our applications separately verify all protocol
conditions and exact distance two. Literal schedules are constructed by the
existing independent width.schedule routine and their row lifetimes checked.

For equal n and output class within rank two, any witness of smaller physical
k dominates every witness of larger k: N_small<N_large and
w_small<=k_small+2<=k_large+1<=w_large. Consequently a class's exact frontier
uses its smallest physical k and the minimum of the two possible widths at
that k. The complete raw classification is retained as separate evidence.
