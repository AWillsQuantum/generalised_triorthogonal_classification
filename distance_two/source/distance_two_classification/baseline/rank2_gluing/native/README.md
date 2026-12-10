# Exact block quotient action

`quotient` computes the action of the physical coordinate automorphism group of
a unit-containing binary self-orthogonal code `D` on `D_perp / D`. The accepted
scope is even `4 <= n <= 22`, `0 <= t <= 4`, `dim D = n/2 - t`.

Input is either command-line arguments or one whitespace-separated input per
standard-input line:

```
quotient n d t D_row_0 ... D_row_(d-1) Q_0 ... Q_(2t-1)
```

The supplied physical quotient lifts must be ordered as symplectic pairs
`e0,f0,e1,f1,...`. The program checks physical bounds, self-orthogonality, unit
containment, full rank, quotient membership and the entire symplectic Gram
matrix. It preserves the caller's input bases in the output.

Each JSON line contains `n`, `t`, `rows`, `quotient_basis`,
`automorphism_order`, `quotient_generators`, `quotient_image_order` and
`quotient_kernel_order`. A generator is a list of images of the ordered quotient
basis; bit `i` is the coefficient of `Q_i`. Identity and duplicate induced
generators are omitted. `ambient_basis` and `ambient_generators` preserve the
original audited actions on even physical vectors modulo the unit. All group
orders are exact GMP integers serialized as JSON integers.

The existing reviewed marked-code canonicalizer supplies all automorphisms of
the flag `<unit> <= D`; these are exactly `Aut(D)`. Each ambient action is
projected into the supplied quotient, with independent preservation/rank/Gram
checks in the helper. To determine the exact image order, a second graph has
coordinate vertices of one color, all positive codewords of `D` of another,
and every word in each coset `D + Q_i` in a separate color. A graph automorphism
is exactly a coordinate automorphism of `D` fixing all quotient basis cosets.
Word supports are unique within each color, so there is no additional word-node
kernel. Thus this graph's exact group order is the kernel order and division
of `|Aut(D)|` gives the image order. The program checks exact divisibility.
It never enumerates the entire symplectic group.

Build using the pinned upstream native build and task-specific GMP paths:

```
python -B build.py --native /path/to/code/code/native \
  --native-build /path/to/upstream-build \
  --gmp-include /path/to/gmpy2 --gmp-library /path/to/libgmp \
  --output /new/isolated/build/quotient
```

Use `--cxx clang++` on the laptop. The immutable `.build.json` binds every
reviewed source dependency, upstream verification receipt, reused object,
compiler/link command and output binary. A snapshot must retain the listed
source closure and the existing relative directory layout. Each output cache
must bind the exact input, worker and build receipt; no production task cache
identity is reused.

`regression.json` records 290 distinct catalogue-code checks, 590 calls including
changed supplied bases, exact independent image closures through dimension4,
exhaustive physical-permutation controls through length8, and malformed-input
rejection. In particular it checks the exceptional length4 kernel of order4,
the length8 two-block kernel of order16, and the faithful unit length10 image
of order10!. These tests supplement the reviewed graph proof.
