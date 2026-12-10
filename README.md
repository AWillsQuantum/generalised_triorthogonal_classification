# Generalised triorthogonal protocols through length 54

## Classifications

| Branch | Scope | Paper or release | Classification Table |
| --- | --- | --- | --- |
| [`gt_54_arXiv_v1`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v1) | Generalised triorthogonal protocols through length 54 at distance at least 3, minimising input count and full footprint. | Companion to [Classification of Generalised Triorthogonal Codes through Length 54, arXiv v1](https://arxiv.org/abs/2609.30860v1). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v1) | [PDF · 74 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/paper-v1/length-54-v1-classification-table.pdf) |
| [`gt_54_arXiv_v2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v2) | The same classification with compressed footprint added as a Pareto objective. | Companion to the second revision of the [same paper](https://arxiv.org/abs/2609.30860). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v2) | [PDF · 120 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/blob/gt_54_arXiv_v2/references/references.pdf) |
| [`gt_distance_2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_distance_2) | Generalised triorthogonal protocols at distance 2 through length 30, minimising input count, full footprint and compressed footprint. | Standalone classification by Adam Wills with no associated paper at present. [Software and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/distance-2-v1) | [CSV.gz · 1.60 GB](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/distance-2-v1/distance-2-frontier-through30.csv.gz) |

If you use a protocol from this branch, the preferred citation is Adam Wills, Shubham P. Jain and Shraddha Singh, [*Classification of Generalised Triorthogonal Codes through Length 54* (arXiv:2609.30860)](https://arxiv.org/abs/2609.30860).

The paper covers the length-54 classification at distance at least 3. It does not contain the standalone distance-2 results.

Current resource notation is `N = k + r`: `N` matrix rows, `k` logical rows,
and `r` stabiliser rows. See [NOTATION.md](NOTATION.md) for the exact mapping
to preserved historical evidence and legacy interfaces. Current public
witnesses use schema `triorthogonal-protocol-witnesses-v2`.

This is the **code and theory delivery** of the classification. The companion
Figshare data delivery supplies the compressed space catalogues, finite censuses and
certificates. Neither delivery needs the original development repository.

The companion [Figshare dataset](https://doi.org/10.6084/m9.figshare.33717319)
has DOI `10.6084/m9.figshare.33717319`.

## Authorship and AI assistance

Authors: **Adam Wills, Shubham P. Jain and Shraddha Singh**.

Developed by Adam Wills with substantial assistance from ChatGPT (OpenAI) in
implementation, testing and computational analysis. Adam Wills directed the
research and takes responsibility for the released results.

Please use [CITATION.cff](CITATION.cff) to cite the software. The citation
authors are Adam Wills, Shubham P. Jain and Shraddha Singh, in that order;
ChatGPT is acknowledged here as an AI development assistant.

## Licence

The original data and documentation in both deliveries are licensed under
[Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
See [LICENSE_DATA.md](LICENSE_DATA.md) for scope, including the data inside
the Figshare archives and this repository's copy of the protocol catalogue.
This does not assign a licence to the project's software or change any
third-party terms.

## Mathematical scope

The protocol matrices have full row rank and pairwise distinct complete columns;
one zero column is permitted in the enumerated domain. The classification covers
`n <= 54` and distance `d_Z >= 3`, including non-completable matrices.
Outputs are identified under **CNOT+S equivalence**, not full Clifford equivalence.
Logical dimension is unrestricted; only nonzero intrinsic magic outputs are
keys. At fixed output and **distance**, the frontier minimises `(n,N)`,
where `N` is the total number of matrix rows, including every logical row.
Compressed footprint is not an objective.

There are **74 Pareto points for 62 output classes**: 67 at distance three,
five at distance four and two at distance five. The largest undominated length
is 53. These are frontier counts, not counts of all protocol matrices.

The complete catalogue is `data/protocols/pareto_frontier.json`. It contains
matrices, distances, leading error coefficients, representative gates and
output-basis certificates. `factorised_representative_gate` displays independent
output factors, for example `T^(tensor 6)` or `CS tensor CCZ`.
`factorised_representative_latex` gives the typeset form. Indices within each
tensor factor are local; `representative_gate` is the expanded, machine-readable
gate in consecutive disjoint qubit blocks. Factorisation is exact; the fixed
short representatives inside factors are not certified minimal. The Figshare
file `pareto_frontier.json` is byte-identical.

The space data comprise 301,029,259 affine-equivalence classes through length
54, including decomposable spaces; 293,172,583 have length 54. The small
`data/spaces/index.json` describes the complete dataset, **not** files all present
in this checkout. Only a length-16 example is included here. Obtain the other
shards from the Figshare data delivery.

## Use GitHub alone

Use Python 3.11 or later. The following checks use only the standard library:

```sh
python -B code/verify_release_integrity.py --allow-extra
python -B code/verify_protocols.py
python -B code/verify_output_factorisation.py
python -B -m unittest discover -s delivery_tests -v
```

`--allow-extra` permits Git's `.git` directory and local build files; it still
checks every distributed file. Do not recreate the manifest to hide a mismatch.
The protocol check independently verifies all 74 witnesses and their output
equivalence separation; it does not establish exhaustion of the search domain.

For the small space example, first install `requirements.txt` in a virtual
environment (`python -m pip install -r requirements.txt`), then run:

```sh
python -B code/read_spaces.py data/spaces/c16/m04/spaces_000000000.utspace.zst --limit 1 --matrix --polynomial --validate
```

## Full audit using both deliveries

Download **all files** in the matching Figshare record to an otherwise empty
directory, here called `../figshare-download`. Keep both ZIP files intact. From
the GitHub checkout, run:

```sh
python -B code/delivery.py verify --data ../figshare-download
python -B code/delivery.py assemble --data ../figshare-download --destination ../classification-audit
cd ../classification-audit
python -B code/verify_release_integrity.py
python -B -m unittest discover -s tests -v
python -B code/verify_classification.py --output ../classification_check.json
```

The destination must not exist and must be outside both deliveries. Assembly
recovers the **exact original release**, including its original manifest and
README. It extracts the ZIP envelopes but leaves `.zst` streams compressed;
it does not expand millions of matrices. Allow about 5.6 GB of additional disk
space for assembly. Regenerating the full classification can require much more
temporary storage and computation.

The original catalogue, retained as `provenance/pareto_frontier_before_factorisation.json`,
has the older output labels because its exact bytes are bound into historical
certificates. Assembly restores those bytes. The current catalogue above has
the same 74 protocols and 62 output IDs, with factored labels and exact basis
certificates. The delivery verifier also checks that this update changes no
scientific fields. See `OUTPUT_FACTORISATION.json` and
`theory/output_factorisation.md`; neither large archive has changed.

The composition verifier joins the finite space induction, protocol source
partitions, logical successor closure and independently checked frontier.
It verifies the retained census bindings, **not** a fresh execution of every
large enumeration. Read `AUDIT_GUIDE.md` and the assembled README for the full
audit and native reproduction commands. Checksums and valid witnesses alone
are not completeness proofs. `AUDIT_STATUS.json` describes the original
classification audit; `DELIVERY_AUDIT.json` describes this packaging check.

## Organisation

- `theory/`: definitions, proofs and complete finite-domain specifications.
- `code/`: all original mathematical algorithms, readers and verifiers.
- `code/native/`, `code/space_native/`: accelerated C++20 implementations.
- `tests/`: original mathematical tests; run these after full assembly.
- `delivery_tests/`: standalone packaging and corruption-rejection tests.
- `resource_estimates/`: the conditional `10^8` core-hour length-56 forecast.
- `provenance/`: original README and original file manifest, retained unchanged.
- `delivery_layout.json`: every original path and its location in the deliveries.
- `packaging/`: reproducible delivery builder and Figshare documentation templates.

Start the theory with `theory/support_correspondence.md` and
`theory/space_classification.md`. The native build requires a POSIX environment,
`g++` with C++20/OpenMP, `ar`, and GMP development files. Python algorithms use
NumPy and `zstandard`. Bundled Bliss source retains its own notices; see
`THIRD_PARTY_NOTICES.md`. A distribution licence for the project's original
software has not yet been assigned; data and documentation are covered by
`LICENSE_DATA.md`, and third-party components retain their own terms.

## Rebuild the delivery layout

After reconstructing the original release, the builder can reproduce its split
without modifying it. From this checkout:

```sh
python -B packaging/build_deliveries.py --source ../classification-audit --destination ../rebuilt-deliveries --templates .
```

The builder generates new package manifests. It does not copy the later audit
receipt, which must be regenerated by testing the new deliveries. Inner data
streams and original files are preserved byte-for-byte; ZIP bytes may depend
on the Python/zlib version. No command here uploads anything.
