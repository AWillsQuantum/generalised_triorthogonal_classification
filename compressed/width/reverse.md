# Reverse exact compressed width decision

```sh
c++ -std=c++17 -O3 compressed/width/reverse.cpp -o /tmp/gt-width-reverse
python3 -B compressed/width/test_reverse.py -v
/tmp/gt-width-reverse --outputs 1 --threshold 6 --seconds 2 < matrix.rows
```

Inputs, logical basis freedoms and the inclusive rotation cost follow the
[forward kernel](README.md). The reverse solver explores the final independent
column first. A positive decision supplies a one-based column order whose
width is checked using both prefix and suffix ranks. The report gives the
decision CPU seconds, number of distinct flats visited and number of
hyperplanes tested. A negative decision requires full exhaustion or the
elementary output-count lower bound. An interrupted search returns `UNKNOWN`.
All three decisions exit with status 0. An invalid matrix or option exits
with status 2.

The default budget per matrix is 1,000,000 distinct flats and 10,000,000
hyperplane tests. Use `--max-states` and `--max-hyperplanes` to change them.
The optional `--seconds` sets a soft process CPU bound, checked every 1,024
hyperplane tests. Zero disables the time bound. Hyperplane and state budgets
are checked exactly. The outer work that reads matrices, compares check
spaces and creates reusable projection profiles is outside the search timer.

## Reusing a check space

`--batch` reads a sequence of matrices from standard input. Begin each matrix
with `@ K W` on its own line, followed by the binary generator rows, output
rows first. Each matrix receives its own decision and limits. The process
reuses the preceding immutable profile whenever both matrices have the same
check space on the same ordered coordinates. Its comparison accepts changes
of check basis. An invalid record stops the batch with a nonzero exit;
callers should check termination status before accepting a batch as complete.

Census workers can call the header-only interface directly.

```cpp
gt_width::Matrix matrix(rows, k);
gt_width::reverse::CheckProfile profile(matrix);
gt_width::reverse::Limits limits;
limits.max_hyperplanes = 10000000;
auto decision = gt_width::reverse::decide(matrix, profile, w, limits);
```

The returned `decision.result` has the same type as the forward result.
The C++ order uses zero-based indices. The profile contains fixed check-row
forms, six-coordinate block rank lookup tables, and a verified distinct
check-syndrome flag. A mismatch between a supplied profile and the matrix
raises an exception. Multiple workers can read an immutable profile.

## Finite proof and replay

Let F be a closed prefix of full-column rank d. A preceding closed prefix
of rank d−1 is the intersection of F with the kernel of a nonzero linear
form on its span. For each such form, the solver constructs the removed
column set. It retains the candidate if the intersection has rank d−1 and

```text
d + check_rank(outside F or removed from F) - total_check_rank <= W.
```

The union in parentheses is the inclusive suffix at the first new independent
rotation. There are exactly 2^d−1 nonzero restrictions, which the solver
enumerates in Gray order. A flat already seen has the same predecessor
problem regardless of the suffix chosen to reach it. If d≤W, the remaining
prefix can run in any order, since its full prefix rank is at most d and
its check suffix rank is at most the total check rank. The reconstructed
order is checked against the original matrix.

To test whether a suffix has check rank at most b, the solver first uses
the cardinality bound when the complete check syndromes are verified
pairwise distinct. Such a suffix contains at most 2^b−1 columns with
nonzero check syndrome. Duplicate check syndromes disable this filter.
Six-coordinate block ranks provide further lower bounds. Any outstanding
test uses Gaussian elimination on the check rows restricted to the suffix.
All tests can reject a suffix only when its true check rank exceeds b.

For a retained negative claim, record the input and exact deterministic
search outcome using the replay tool.

```sh
python3 -B compressed/width/reverse.replay.py record /tmp/gt-width-reverse \
  --outputs 1 --threshold 6 < matrix.rows > no-receipt.json
python3 -B compressed/width/reverse.replay.py verify /tmp/gt-width-reverse no-receipt.json
```

The receipt includes the ordered matrix, its output split, a SHA-256 digest
binding both, the versioned algorithm, finite search counts, and a 64-bit
traversal checksum. Verification repeats the full decision with the recorded
state and hyperplane counts as hard bounds. The checksum detects changes in
traversal; the mathematical exclusion comes from rerunning exhaustive search.
A time limit, interrupted batch or unfinished subproblem cannot produce a
negative receipt.

## Published-witness benchmark

```sh
python3 -B compressed/width/reverse.benchmark.py /tmp/gt-width-reverse \
  data/pareto_frontier.json > reverse-incumbents.json
```

The benchmark tests every integer threshold from k through N on every public
witness. It verifies feasible schedules using independently constructed row
lifetimes and repeats the threshold immediately below each minimum using
the separate Python implementation in `research/compressed/code/width.py`.
The included [result](reverse.incumbents.json) covers these witnesses only.
For the 74 witnesses, the 561 thresholds returned 380 negative and 181
positive decisions. The Python cross-check left zero unresolved thresholds
at the reported witness minima. Running time on old frontier witnesses
does not establish the cost of searching all protocols through length 54.
