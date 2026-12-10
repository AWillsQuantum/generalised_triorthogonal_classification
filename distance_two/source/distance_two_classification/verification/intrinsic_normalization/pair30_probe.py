"""Additional exact invariants for the n30 intrinsic14 descriptor pair."""
from collections import Counter
import itertools
import json
from pathlib import Path
import numpy as np
from audit_descriptor_scope import all_ranks, initial, refine, spanning
from independent_audit import HERE, tensor, sha

D2 = HERE.parents[1]
CORPUS = D2 / 'staging/intrinsic-input-n30k14-b03dc5ffd63a3489'


def setup(words):
    q = 14
    colors = initial(q, all_ranks(q, words))
    for _ in range(3):
        new = refine(q, colors)
        if len(new) == len(colors):
            break
        colors = new
        if spanning(q, colors) <= 256:
            break
    # The descriptor's additional terminal refinement gives canonical colors.
    colors = refine(q, colors)
    ordered = list(colors.items())
    labels = np.zeros(1 << q, dtype=np.int64)
    for color, (_, points) in enumerate(ordered):
        labels[points] = color + 1
    qtable = np.array(tensor(q, words), dtype=np.uint32)
    products = np.zeros((1 << q, q), dtype=np.uint32)
    for j in range(q):
        products[1 << j:1 << (j + 1)] = products[:1 << j] ^ qtable[j]
    return colors, labels, products


def kernels(vectors, products):
    q = products.shape[1]
    result = []
    for a in vectors:
        covectors = np.zeros(1 << q, dtype=np.uint32)
        for j in range(q):
            covectors[1 << j:1 << (j + 1)] = covectors[:1 << j] ^ products[a, j]
        result.append(covectors == 0)
    return result


def main():
    rows = [json.loads(line) for line in (CORPUS / 'inputs.jsonl').open()]
    reports = []
    for index in (149, 266):
        colors, labels, products = setup(rows[index]['words'])
        rare = [points for _, points in colors.items() if len(points) <= 7]
        descriptors = []
        for points in rare:
            masks = kernels(points, products)
            by_size = []
            for size in range(1, min(len(points), 3) + 1):
                values = []
                for selected in itertools.combinations(range(len(points)), size):
                    common = np.logical_and.reduce([masks[i] for i in selected])
                    values.append(tuple(map(int, np.bincount(labels[common], minlength=len(colors) + 1))))
                by_size.append(sorted(Counter(values).items()))
            descriptors.append(dict(class_size=len(points), intersections=by_size))
        report = dict(index=index, descriptors=descriptors)
        reports.append(report)
    print(json.dumps(dict(equal=reports[0]['descriptors'] == reports[1]['descriptors'], reports=reports)))


if __name__ == '__main__':
    main()
