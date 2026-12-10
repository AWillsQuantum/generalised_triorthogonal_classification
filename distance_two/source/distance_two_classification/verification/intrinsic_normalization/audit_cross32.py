"""Explicit quotient equivalences proving dominance of three unit32 protocols."""
import json
from pathlib import Path
from audit_descriptor_scope import all_ranks
from audit_pair30 import combine, solve
from independent_audit import HERE, image, rank, sha
from independent_physical import physical_words

D2 = HERE.parents[1]
PATHS = [D2 / 'staging/intrinsic-input-n30k14-b03dc5ffd63a3489',
         D2 / 'staging/intrinsic-input-n32k15-6a243818daa454ce']


def independent_basis(vectors):
    output = []
    for v in vectors:
        if rank([*output, v]) > len(output):
            output.append(v)
    return output


def star_basis(rows):
    q = len(rows)
    assert q == 11
    ranks = all_ranks(q, physical_words(rows))
    low = [i for i in range(1, 1 << q) if ranks[i] == 2]
    assert len(low) == 1023
    symplectic = independent_basis(low)
    assert len(symplectic) == 10
    a = next(i for i in range(1, 1 << q) if rank([*symplectic, i]) == q)
    physical_a = combine(rows, a)
    def omega(x, y):
        return (physical_a & combine(rows, x) & combine(rows, y)).bit_count() % 2
    basis = [a]
    while symplectic:
        u = symplectic[0]
        v = next(x for x in symplectic[1:] if omega(u, x))
        basis += [u, v]
        orthogonal = [x ^ (u if omega(x, v) else 0) ^ (v if omega(x, u) else 0) for x in symplectic]
        symplectic = independent_basis(orthogonal)
    assert len(basis) == rank(basis) == q
    target = []
    for c in range(q):
        target.append(0)
        target.extend(0 for _ in range(c))
        target.extend(int(a == 0 and b % 2 == 1 and c == b + 1) for a in range(c) for b in range(a + 1, c))
    words = [sum(v << j for j, v in enumerate(target[start:start + 64])) for start in range(0, len(target), 64)]
    assert image(q, physical_words(rows), basis) == words
    return basis, words


def main():
    corpora = [[json.loads(line) for line in (path / 'inputs.jsonl').open()] for path in PATHS]
    metadata = [json.loads((path / 'corpus.json').read_bytes()) for path in PATHS]
    raw = [[json.loads(line) for line in (D2 / meta['origin']).open()] for meta in metadata]
    for path, meta in zip(PATHS, metadata, strict=True):
        assert sha(path / 'inputs.jsonl') == meta['inputs_sha256']
        assert sha(D2 / meta['origin']) == meta['raw_sha256']
    probe_path = HERE / 'cross32-centroid-probe.json'
    probe = json.loads(probe_path.read_bytes())
    graph_path = HERE / 'cross32-leaf-graph-results.jsonl'
    graph = [json.loads(line) for line in graph_path.open()]
    graph_indices = {0: 0, 1: 1, 4: 2, 5: 3}
    ordered_indices = [463, 2364, 12, 2558, 149, 2285]
    canonical_bases = []
    canonical_words = []
    star_proofs = []
    for position, (index, decomposition) in enumerate(zip(ordered_indices, probe, strict=True)):
        side = position % 2
        item = corpora[side][index]
        full = item['intrinsic_physical_rows']
        assert item['index'] == index == decomposition['index'] and len(full) == 14
        assert physical_words(full) == item['words']
        three = next(rows for rows in decomposition['leaves'] if len(rows) == 3)
        eleven = next(rows for rows in decomposition['leaves'] if len(rows) == 11)
        assert len(decomposition['leaves']) == 2
        assert rank(three + eleven) == rank(three + eleven + full) == 14
        assert all((x & y & z).bit_count() % 2 == 0 for x in three for y in eleven for z in full)
        assert physical_words(three) == [64]  # unique nonzero alternating form in dimension3
        if position in (2, 3):
            leaf_basis, leaf_words = star_basis(eleven)
            star_proofs.append(dict(position=position, basis=leaf_basis, words=leaf_words))
        else:
            result = graph[graph_indices[position]]
            leaf_basis, leaf_words = result['basis'], result['words']
            assert image(11, physical_words(eleven), leaf_basis) == leaf_words
        transformed = three + [combine(eleven, v) for v in leaf_basis]
        basis = [solve(full, row) for row in transformed]
        assert len(basis) == rank(basis) == 14
        words = image(14, item['words'], basis)
        assert words == physical_words(transformed)
        canonical_bases.append(basis)
        canonical_words.append(words)
    equivalences = []
    for pair in range(3):
        left_index, right_index = ordered_indices[2 * pair:2 * pair + 2]
        left, right = corpora[0][left_index], corpora[1][right_index]
        left_basis, right_basis = canonical_bases[2 * pair:2 * pair + 2]
        assert canonical_words[2 * pair] == canonical_words[2 * pair + 1]
        forward = [combine(right_basis, solve(left_basis, 1 << j)) for j in range(14)]
        assert image(14, right['words'], forward) == left['words'] and rank(forward) == 14
        right_rows = raw[1][right_index]['logical_rows']
        chosen = right['intrinsic_physical_rows']
        # Lift each quotient coordinate to the original15 physical logical rows;
        # the unused radical direction is retained in the protocol and its cost.
        chosen_coordinates = [solve(right_rows, value) for value in chosen]
        lifted = [combine(chosen_coordinates, value) for value in forward]
        assert physical_words([combine(right_rows, value) for value in lifted]) == left['words']
        pairs = [a & b for a in right_rows for b in right_rows]
        contraction = lambda word: sum(((word & ab).bit_count() % 2) << i for i, ab in enumerate(pairs))
        assert rank(map(contraction, right_rows)) == 14 and rank(right_rows) == 15
        assert all(raw[side][idx]['d_Z'] == 2 for side, idx in ((0, left_index), (1, right_index)))
        equivalences.append(dict(left_n=30, left_index=left_index, right_n=32, right_index=right_index,
            intrinsic_dimension=14, left_physical_k=14, right_physical_k=15,
            left_words=left['words'], right_words=right['words'], common_words=canonical_words[2 * pair],
            left_canonical_basis=left_basis, right_canonical_basis=right_basis,
            left_intrinsic_standard_basis_in_right_intrinsic_coordinates=forward,
            left_intrinsic_standard_basis_in_right_physical_logicals=lifted,
            left_costs=dict(n=30,N=15,w=15), right_costs=dict(n=32,N=16,w=16),
            dominance='Strictly improves all three Pareto objectives for the same intrinsic output and exact distance2.'))
    result = dict(schema='d2-explicit-cross-stratum-equivalence-v1', status='PASS', equivalences=equivalences,
        source_sha256=sha(Path(__file__)), independent_tensor_algebra_sha256=sha(HERE / 'independent_audit.py'),
        basis_solver_sha256=sha(HERE / 'audit_pair30.py'),
        corpus_sha256=[sha(path / 'corpus.json') for path in PATHS],
        raw_sha256=[meta['raw_sha256'] for meta in metadata],
        centroid_probe_sha256=sha(probe_path), leaf_graph_result_sha256=sha(graph_path),
        leaf_graph_build_sha256=sha(HERE / 'cross32-one.build.json'),
        star_normal_form_proofs=star_proofs,
        scope='Only these three explicit cross-stratum equivalences and their dominance; no completeness claim for intrinsic14 through33.')
    destination = HERE / 'cross32-q14-equivalences.json'
    assert not destination.exists()
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status='PASS', pairs=[(x['left_index'], x['right_index']) for x in equivalences],
                         dominated_costs=[30,15,15,32,16,16])))


if __name__ == '__main__':
    main()
