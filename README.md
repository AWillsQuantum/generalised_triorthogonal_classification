# Generalised triorthogonal protocols through length 54: compressed footprint

## Classifications

| Branch | Scope | Paper or release | Classification Table |
| --- | --- | --- | --- |
| [`gt_54_arXiv_v1`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v1) | Generalised triorthogonal protocols through length 54 at distance at least 3, minimising input count and full footprint. | Companion to [Classification of Generalised Triorthogonal Codes through Length 54, arXiv v1](https://arxiv.org/abs/2609.30860v1). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v1) | [PDF · 74 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/paper-v1/length-54-v1-classification-table.pdf) |
| [`gt_54_arXiv_v2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_54_arXiv_v2) | The same classification with compressed footprint added as a Pareto objective. | Companion to the second revision of the [same paper](https://arxiv.org/abs/2609.30860). [Code and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/paper-v2) | [PDF · 120 points](https://github.com/AWillsQuantum/magic-state-distillation-classification/blob/gt_54_arXiv_v2/references/references.pdf) |
| [`gt_distance_2`](https://github.com/AWillsQuantum/magic-state-distillation-classification/tree/gt_distance_2) | Generalised triorthogonal protocols at distance 2 through length 30, minimising input count, full footprint and compressed footprint. | Standalone classification by Adam Wills with no associated paper at present. [Software and data release](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/tag/distance-2-v1) | [CSV.gz · 1.60 GB](https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/distance-2-v1/distance-2-frontier-through30.csv.gz) |

If you use a protocol from this branch, the preferred citation is Adam Wills, Shubham P. Jain and Shraddha Singh, [*Classification of Generalised Triorthogonal Codes through Length 54* (arXiv:2609.30860)](https://arxiv.org/abs/2609.30860).

The paper covers the length-54 classification at distance at least 3. It does not contain the standalone distance-2 results.

This branch contains the compressed-footprint extension prepared for the second
arXiv revision. It uses the same protocol domain as v1 and adds compressed
footprint `w` to the Pareto costs `(n,N,w)`, at fixed CNOT+S output class and
distance. Here `n` is input T count and `N=k+r` is the full row count.
The resource model and exhaustive reductions are in [compressed/METHOD.md](compressed/METHOD.md).

There are **120 Pareto triples across 62 output classes**: 107 at distance 3,
nine at distance 4 and four at distance 5. The original 74 `(n,N)` points are
recovered exactly when `w` is projected away and dominance is recomputed.

- [Classification catalogue with 120 executable witnesses](compressed/data/frontier-through54.json).
- [Fresh-checkout reproduction and audit instructions](compressed/REPRODUCE.md).
- [Evidence asset download and SHA-256 manifest](compressed/ASSETS.json).
- [Public protocol attribution tables](references/README.md), kept separate from classification data.

The complete retained evidence is a GitHub release asset; the original Figshare
**v1** data is also required for the domain-coverage audit. Neither audit needs
the original development repository or a cluster login. The quick independent
witness/width/projection check uses Python 3.11+ and only the standard library:

```sh
python -B code/verify_release_integrity.py --allow-extra
python -B compressed/code/verify.py --output ../compressed-witness-audit.json
```

The original v1 code, theory, catalogue and audit instructions remain in place
for the inherited classification premises. Those files describe the original
74-point two-objective classification, not the new three-objective result.
[The preserved v1 README](provenance/README-arxiv-v1.md) explains their layout.
The new [coverage replay](compressed/REPRODUCE.md#coverage-and-recovery-replay)
checks the extended frontier's complete source/recovery composition; it does
not claim to freshly repeat every large native enumeration.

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
