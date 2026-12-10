# Exact compressed-width threshold search

The solver decides whether a row-split factory matrix has a recycled logical
width of at most a given threshold. It allows arbitrary changes of check
basis, changes of logical basis modulo the checks, shifts of logical rows by
checks, and permutations of the commuting input rotations. All logical outputs
remain live through the final rotation. The caller supplies a factory from the
desired classification domain and verifies its output and distance separately.

## Command line

From the project root, build with GCC or Clang supporting C++17.

```sh
c++ -O3 -std=c++17 compressed/width/width.cpp -o /tmp/gt-width
python3 compressed/width/test_width.py -v
```

Read one matrix from standard input, with one binary row per line and the
`K` output rows first. Empty lines are skipped. Matrices have full row rank
and 1–54 columns. A zero or repeated column is valid input for the width
calculation. For a catalogue witness, the stored `generator_matrix_rows` are
already in this format.

```sh
/tmp/gt-width --outputs 1 --threshold 4 --max-states 1000000 <<'MATRIX'
111111100000000
101010101010101
011001100110011
000111100001111
000000011111111
MATRIX
```

The solver prints one JSON object. A `YES` includes `order_1based` and the
recomputed `width_of_order` of that permutation after basis optimisation.
A `NO` certifies that all schedules exceed the threshold under the stated
model. An `UNKNOWN` records the limit reached and leaves both outcomes open.
All three decisions exit with status 0. Invalid input exits with status 2
and writes diagnostics on standard error.

The default search limit is 1,000,000 distinct visited flats. Set
`--max-states COUNT` to a positive integer to change it. The memo table grows
as needed. It stores 64-bit remaining-column masks in an open-addressed table
with at most 75% occupancy and briefly keeps two tables while growing.
`--seconds S` sets an optional single-process CPU time limit, sampled during
branching. The default 0 disables the time limit. The JSON reports the states
visited and CPU seconds spent in the decision. Exact numerical width for an
individual factory requires a feasible schedule and exclusion of every smaller
width, which can be established by one `NO` at the immediately lower threshold.

Census programs can include `width.hpp` and call `gt_width::decide` directly.
The C++ result represents its order with zero-based indices. Each call owns its
search state. The CPU timer uses process CPU time, so for per-worker time
budgets use separate processes. The state limit is per call in either case.

## Why the decision is exact

Write `R` for the full row space, `H` for the check space and `r` for its
dimension. For a fixed column order the smallest peak width over allowed
bases is

```text
max_j [ rank(R restricted to columns 1..j)
      + rank(H restricted to columns j..n) - r ].
```

At rotation j, rows that have not started vanish on the prefix ending at j.
Checks that have finished vanish on the suffix starting at j. These two
subspaces bound the number of inactive rows. Their bounds can both be
attained at every position. Indeed, in R, the subspaces of rows vanishing
on successive prefixes form one flag. The subspaces of H vanishing on
successive suffixes form another flag, which extends through H to R. Two
flags admit a common adapted basis, obtained by extending bases of their
successive intersections. The basis vectors in H are the checks. The
remaining basis vectors give an allowed choice of logical representatives.
This proves the formula including its shared endpoint j.

After choosing the next independent column, move every remaining column in
the span of the enlarged prefix immediately after it. This leaves the
prefix rank constant while the check rank of the suffix can only decrease.
The moved columns therefore cost no more than the independent column that
preceded them. At later rotations, the span of the prefix is unaffected by
the move and the check rank of the suffix cannot increase. Thus some optimal
order processes the entire closure of every prefix before increasing rank
again.

At a closed prefix of rank d, the next independent column has cost
`d + 1 + rank(H restricted to the remaining columns) - r`. The solver
memoises the remaining-column mask, tests that bound, and visits each
distinct one-rank extension of the full-column span. It emits the chosen
order by expanding the successive closures. All-zero columns can go at
the beginning. The search depth is at most the row rank. Its number of
flats can still be exponential.
