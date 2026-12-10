This is an isolated fork of the complete isotropic-subspace orbit enumerator in
`code/code/native/src/marked_code_canonical.cpp`, and its two result structures.
It keeps the source through `enumerate_isotropic_subspace_orbits` and places it
in namespace `d2_exact`. The later tensor-filtered enumeration APIs are omitted.
The upstream sources and their ABI are unchanged.

The mathematical enumeration and canonical augmentation are unchanged. The
differences are arbitrary-precision GMP group orders, kernel orders, orbit sizes
and weighted sums, with exact extraction from Bliss's `get_group_size()`.
Approximate group orders and fixed-width overflow guards are removed. Diagnostic
counters of materialized nodes remain fixed-width; they cannot approach their
limit within the supported finite-memory execution.

`worker_exact.cpp` uses the fork, retains arbitrary-precision counts in its JSON
records, and supports logical dimension through eleven. The extended tensor
graph differs only in its tested dimension limit. Python reads JSON integers
without loss of precision. Dimension eleven can use about 2 GB for tensor graph
canonicalization, and batch memory requests must allow for this.

Build the original native dependency objects, then run `baseline/build_exact.py`
with `--native-build` and the same compiler/GMP arguments. Run
`baseline/test_exact.py` against the previous `worker-empty` binary. This compares
every baseline logical task through sixteen, including the first impossible
logical dimension, and checks independent symplectic counts at lengths twenty
through twenty-six. The length-twenty-two, dimension-five count exceeds 64 bits.
