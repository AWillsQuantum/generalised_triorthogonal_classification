# BCF10: Boolean Cubic Forms in Ten Variables

DOI: https://doi.org/10.5281/zenodo.20773273

This directory contains data for the 3,691,560 nonzero GL(10,2)-orbits in
`RM(3,10) / RM(2,10)`, equivalently Boolean cubic forms in ten variables.  All
rows use the order of `catalog.txt`.

## Related Papers

This dataset accompanies the following papers by Kirill Khoruzhii, Patrick
Gelß, and Sebastian Pokutta:

- Classification of Boolean Cubic Forms in Ten Variables
- The Weight Distribution of the Third-Order Reed--Muller Code of Length 2048

## Files

```text
name                    shape             dtype    description
----------------------  ----------------  -------  ------------------------------------------------------------
catalog.txt             -                 text     Text catalogue: id, representative, stabilizer order.
forms.npy               (3691560, 2)      uint64   Packed cubic representatives.
dims.npy                (3691560,)        uint8    Natural dimension n.
stabilizers.npy         (3691560,)        uint64   Stabilizer order in the natural dimension.
hashes.npy              (3691560,)        uint64   bcf10::inv::hash value.
decompositions.npy      (3691560, 7)      uint32   Alternating-rank decomposition terms.
enumerators.npy         (3691560, 65)     uint64   Coset weight enumerators for f + RM(2,10).
enumerator_rm3_10.txt   -                 text     Weight enumerator of RM(3,10).
enumerator_rm3_11.txt   -                 text     Weight enumerator of RM(3,11).
corrections_rm2.npy     (3691560,)        uint64   Closest corrections in RM(2,10).
corrections_rm6.npy     (3691560, 14)     uint64   Corrections in RM(6,10) for cocubic representatives.
```

## Code

```text
name           description
-------------  ------------------------------------------------------------------------
verify.py      Python script checking consistency of the data files.
reproduce.cpp  C++20 source recomputing the main quantities for one editable form.
invariant.h    C++20 header with a reference GL-invariant hash for 10-variable cubic forms.
stabilizer.h   C++20 header with reference natural dimension and stabilizer order.
enumerator.h   C++20 header with a reference exact RM(2,10) coset enumerator.
```

The `.h` files are independent single-header implementations and do not require the other headers.  `reproduce.cpp` depends only on these headers; it does not read any `.txt`, `.npy`, or `.py` file.  `verify.py` checks the data files directly and does not use the C++ sources.

## File Details

### `catalog.txt`

One data row per orbit:

```text
id  representative  |St|
```

`id` is 1-based.  `representative` is a sum of cubic monomials such as `012+034+056`, where `012` denotes `x0*x1*x2`.  `|St|` is the stabilizer order in the natural dimension of the form.

### `forms.npy`

The two words store the 120 coefficients of degree-3 monomials in lexicographic order:

```text
012, 013, ..., 789
```

Bits `0..63` are in column 0, bits `64..119` are in column 1.

### `decompositions.npy`

Each nonzero entry is one rank-1 alternating term packed as three 10-bit vectors:

```text
term = r0 | (r1 << 10) | (r2 << 20)
```

Here `r0,r1,r2` are the RREF basis vectors of the corresponding 3-dimensional subspace of `F_2^10`.  Empty slots are zero.  The XOR of the listed terms reconstructs the corresponding row of `forms.npy` exactly.

### `enumerators.npy`

Coset weight enumerators are stored only for weights

```text
0, 8, 16, ..., 512
```

For row `i`, column `j` stores the number of words of weight `8*j` in `forms[i] + RM(2,10)`.  The remaining weights are determined by symmetry because `RM(2,10)` contains the constant word.  The exact second-order distance is the first nonzero column index times 8.

### `enumerator_rm3_10.txt` and `enumerator_rm3_11.txt`

These files store the full weight enumerators of `RM(3,10)` and `RM(3,11)` in
polynomial form, with only nonzero coefficients printed.  The `RM(3,10)`
enumerator is the known Brier--Langevin value
(doi:10.1109/ITW.2003.1216724), included as a reference check.  The `RM(3,11)`
enumerator is assembled from `enumerators.npy` by the Sarwate recursion, with
orbit sizes computed from `stabilizers.npy`; `verify.py` recomputes both
assemblies and compares them with these text files.

### `corrections_rm2.npy`

Each entry packs a polynomial `q in RM(2,10)`:

```text
bits 0..44   degree-2 coefficients x_i*x_j, i<j, lexicographic order
bits 45..54  degree-1 coefficients x_i
bit  55      constant coefficient
```

For the corresponding cubic representative `f`, the distance is `wt(f+q)`.

### `corrections_rm6.npy`

Each row packs the 848 ANF coefficients of a polynomial `p in RM(6,10)`:

```text
degree 0, then degree 1, ..., then degree 6;
within each degree, monomials are in lexicographic order.
```

Bit `k` is stored in word `k//64`, bit `k%64`.  The unused high bits of the last
word are zero.

The cocubic representative `g` is obtained from the corresponding cubic representative by replacing each monomial `x_i*x_j*x_k` with the product of the other seven variables.  The stored correction satisfies `wt(g+p) <= 32`.

## Code Details

The headers are single-file C++20 reference implementations:

```cpp
U64 h = bcf10::inv::hash(lo, hi);
int n = bcf10::st::dim(lo, hi);
U64 s = bcf10::st::order(lo, hi);
std::array<bcf10::enu::U64, 66> r =
    bcf10::enu::compute_coset_weight_enumerator(lo, hi);
```

Here `lo,hi` are packed as in `forms.npy`.  For the enumerator output, `r[0]`
is one closest `RM(2,10)` correction, packed as in `corrections_rm2.npy`.  For
`0 <= k <= 64`, `r[1+k]` is the number of words of weight `8*k` in the coset.

### `reproduce.cpp`

Compile from this directory:

```text
g++ -std=c++20 -O3 reproduce.cpp -o reproduce
```

The program contains one editable form `FORM`.  To check another form, replace
`FORM` inside `reproduce.cpp`.  It computes `dim`, `|St|`, the invariant hash,
the exact `RM(2,10)` coset enumerator, and a closest witness. It also prints
compact checks, including sampled `GL(10,2)` image hash invariance.

Typical output for the included form; timings are machine-dependent:

```text
BCF10 reproduction example (single-threaded; may take a few minutes)

quantity                        value
------------------------------  ----------------------
form                            017+034+058+146+257+259+269+356+379+468+489+678
dim                             10
|St|                            384
invariant hash                  d58690f8dbfdec9e
d2                              408
witness                         03+04+05+09+25+0

check                           status
------------------------------  ----------------------
GL(10,2) image hashes match     OK
coset size is 2^56              OK
enumerator divisible by 2^dim   OK
witness attains d2              OK

operation                       time, s
------------------------------  ----------------------
invariant                       0.001253
stabilizer                      0.007705
enumerator                      169.496

coset enumerator / 2^dim
408:4160 416:134400 424:3012416 432:47806464 440:543929216 448:4654207488 456:30550505344 464:155604375552 472:616329946816 480:1900153520896 488:4559225219520 496:8515599478784 504:12385533426944 512:14032253041664
```

## `verify.py`

Run from this directory:

```text
python verify.py
```

Requires `numpy` and `numba`.

The checks for `enumerator_rm3_10.txt` and `enumerator_rm3_11.txt` assemble the corresponding
weight enumerators from `enumerators.npy` and orbit sizes.  The comparison is
performed modulo several 31-bit primes whose product exceeds the maximum
possible coefficient difference, so equality modulo all primes certifies exact
equality.

The histograms summarize the catalogue rows by natural dimension, by exact
second-order distance `d2` separately for degenerate and nondegenerate forms,
and by alternating rank, computed as the number of nonzero terms in
`decompositions.npy`.

Expected output:

```text
check                                              status
-------------------------------------------------  ------
forms use at most their natural dimension              OK
orbit-stabilizer sum is 2^120 - 1                      OK
catalog.txt matches forms.npy and stabilizers.npy      OK
each enumerator has total coset size 2^56              OK
enumerators are divisible by 2^dim                     OK
enumerators assemble enumerator_rm3_10.txt             OK
enumerators assemble enumerator_rm3_11.txt             OK
alternating decompositions reconstruct forms           OK
RM(2,10) corrections attain d2                         OK
RM(6,10) corrections give weight <= 32                 OK

histogram         counts
----------------  ------
dims              3:1 5:1 6:3 7:6 8:20 9:317 10:3691212
d2 degenerate     128:1 192:1 224:2 240:1 256:2 272:1 288:8 296:1 304:4 312:1 320:21 328:3 336:29 344:19 352:72 360:67 368:76 376:29 384:6 392:4
d2 nondegenerate  296:1 304:1 312:1 320:4 328:3 336:17 344:26 352:97 360:238 368:1282 376:10946 384:225012 392:2336848 400:1116557 408:179
alternating rank  1:1 2:2 3:8 4:48 5:1412 6:2947487 7:742602
```
