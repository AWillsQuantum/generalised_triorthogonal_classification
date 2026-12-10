"""Independent NumPy/integer audit of the finite n32 maximal descriptor claim."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time
import numpy as np
from independent_audit import HERE, ENV, tensor, rank, sha
from independent_physical import physical_words

D2 = HERE.parents[1]
CORPUS = D2 / 'staging/intrinsic-input-n32k15-6a243818daa454ce'


def all_ranks(q, words):
    basis = np.array(tensor(q, words), dtype=np.uint32)
    n = 1 << q
    matrices = np.zeros((n, q), dtype=np.uint32)
    for j in range(q):
        matrices[1 << j:1 << (j + 1)] = matrices[:1 << j] ^ basis[j]
    pivots = np.zeros_like(matrices)
    ranks = np.zeros(n, dtype=np.uint32)
    for j in range(q):
        values = matrices[:, j].copy()
        for b in range(q):
            active = ((values >> b) & 1).astype(bool)
            new = active & (pivots[:, b] == 0)
            pivots[new, b] = values[new]
            ranks[new] += 1
            values[active] ^= pivots[active, b]
    assert ranks[0] == 0 and np.all(ranks[1:] > 0)
    return ranks


def classes(signatures):
    result = defaultdict(list)
    for v in range(1, len(signatures)):
        result[tuple(map(int, signatures[v]))].append(v)
    return dict(sorted(result.items()))


def initial(q, ranks):
    by_rank = {int(r): np.flatnonzero(ranks == r).tolist() for r in sorted(set(ranks[1:]))}
    ids = np.arange(len(ranks), dtype=np.uint32)
    pieces = [ranks[:, None]]
    used = 0
    for r, points in sorted(by_rank.items(), key=lambda pair: (len(pair[1]), pair[0])):
        if used + len(points) > 128:
            break
        hist = np.zeros((len(ranks), q + 1), dtype=np.uint32)
        for x in points:
            hist[ids, ranks[ids ^ x]] += 1
        pieces.append(hist)
        used += len(points)
    return classes(np.concatenate(pieces, axis=1))


def spanning(q, colors):
    basis = []
    count = 0
    for signature, points in sorted(colors.items(), key=lambda pair: (len(pair[1]), pair[0])):
        after = rank([*basis, *points])
        if after == len(basis):
            continue
        for v in points:
            if rank([*basis, v]) > len(basis):
                basis.append(v)
        count += len(points)
        if len(basis) == q:
            return count
    raise AssertionError('Invariant points do not span')


def transform(values):
    out = values.copy()
    half = 1
    while half < len(out):
        blocks = out.reshape(-1, 2 * half)
        a, b = blocks[:, :half].copy(), blocks[:, half:].copy()
        blocks[:, :half], blocks[:, half:] = a + b, a - b
        half *= 2
    return out


def refine(q, colors):
    n = 1 << q
    ordered = list(colors.items())
    labels = np.zeros(n, dtype=np.int64)
    for color, (_, points) in enumerate(ordered):
        labels[points] = color
    chosen = sorted(range(len(ordered)), key=lambda i: (len(ordered[i][1]), i))[:12]
    transformed = []
    for i in chosen:
        vector = np.zeros(n, dtype=np.int64)
        vector[ordered[i][1]] = 1
        transformed.append(transform(vector))
    signatures = [labels]
    for i, left in enumerate(transformed):
        for right in transformed[i:]:
            sums = transform(left * right)
            assert np.all(sums >= 0) and np.all(sums % n == 0) and np.all(sums <= n * n)
            signatures.append(sums // n)
    return classes(np.stack(signatures, axis=1))


def descriptor(q, words):
    colors = initial(q, all_ranks(q, words))
    count = spanning(q, colors)
    partitions = []
    if count > 256:
        for _ in range(3):
            next_colors = refine(q, colors)
            if len(next_colors) == len(colors):
                break
            partitions.append(colors)
            colors = next_colors
            count = spanning(q, colors)
            if count <= 256:
                break
    answer = dict(q=q, bounded=count <= 1024, primal_points=count)
    if count > 1024:
        partitions += [colors, refine(q, colors)]
        answer['descriptor'] = [[[list(signature), len(points)] for signature, points in partition.items()]
                                for partition in partitions]
    return answer


def main():
    start = time.monotonic()
    corpus = json.loads((CORPUS / 'corpus.json').read_bytes())
    inputs = [json.loads(line) for line in (CORPUS / 'inputs.jsonl').open()]
    raw_path = D2 / corpus['origin']
    raw_bytes = raw_path.read_bytes().splitlines(keepends=True)
    raw = [json.loads(line) for line in raw_bytes]
    census = raw.pop()
    proof_path = raw_path.with_name('q15-ledger.proof.json')
    proof = json.loads(proof_path.read_bytes())
    audit_path = raw_path.with_name('independent-audit.json')
    audit = json.loads(audit_path.read_bytes())
    assert corpus['inputs_sha256'] == sha(CORPUS / 'inputs.jsonl')
    assert corpus['raw_sha256'] == sha(raw_path) and corpus['source_proof_sha256'] == sha(proof_path)
    assert audit['status'] == 'PASS' and audit['native_proof_sha256'] == sha(proof_path)
    assert audit['native_ledger_sha256'] == proof['ledger_sha256']
    assert len(inputs) == len(raw) == corpus['inputs'] == audit['projective_orbits'] == 2564
    assert census == proof['census'] and census['nonzero_representatives'] == 2564
    dimensions = Counter()
    for i, (item, record) in enumerate(zip(inputs, raw, strict=True)):
        assert item['index'] == i and item['physical_k'] == record['k'] == 15
        assert item['raw_record_sha256'] == hashlib.sha256(raw_bytes[i]).hexdigest()
        chosen, full = item['intrinsic_physical_rows'], record['logical_rows']
        q = len(chosen)
        assert rank(full + chosen) == rank(full) == 15
        pairs = [a & b for a in full for b in full]
        contraction = lambda row: sum(((row & pair).bit_count() % 2) << j for j, pair in enumerate(pairs))
        assert rank(map(contraction, chosen)) == q == record['intrinsic_k'] == rank(map(contraction, full))
        assert physical_words(chosen) == item['words']
        dimensions[q] += 1
    profile_path = HERE / 'full32-max-descriptor-profile.json'
    profile = json.loads(profile_path.read_bytes())
    assert profile['corpus_sha256'] == sha(CORPUS / 'corpus.json')
    assert profile['inputs_sha256'] == sha(CORPUS / 'inputs.jsonl')
    assert profile['binary_sha256'] == sha(HERE / 'descriptor')
    expected = {}
    for group in profile['unbounded_groups']:
        assert len(group['indices']) == 1
        i = group['indices'][0]
        assert i not in expected
        value = profile['descriptors'][group['descriptor_sha256']]
        exact = json.dumps([group['q'], value], separators=(',', ':'))
        assert hashlib.sha256(exact.encode()).hexdigest() == group['descriptor_sha256']
        expected[i] = (group['q'], value)
    assert len(expected) == len(profile['descriptors']) == 48
    # Re-evaluate all branch predicates from the reviewed normalizer, including
    # bounded records omitted from the descriptor table.
    def branches(batch):
        payload = ''.join(' '.join(map(str, [len(row['intrinsic_physical_rows']), *row['words']])) + '\n' for row in batch)
        result = subprocess.run([str(HERE / 'normalize'), '--select-only'], input=payload, capture_output=True,
            text=True, check=True, timeout=600, env=ENV)
        answers = [json.loads(line) for line in result.stdout.splitlines()]
        assert len(answers) == len(batch)
        return answers
    answers = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(branches, [inputs[i:i + 32] for i in range(0, len(inputs), 32)]):
            answers.extend(batch)
    assert {i for i, item in enumerate(answers) if not item['bounded']} == set(expected)
    bounded = Counter(item['q'] for item in answers if item['bounded'])
    assert dict(bounded) == {int(q): count for q, count in profile['bounded_by_q'].items()}
    # Entire descriptor arrays are recomputed using an independently written
    # low-pivot, vectorized GF(2) rank algorithm and exact integer convolution.
    exact_values = set()
    for completed, (index, (q, value)) in enumerate(sorted(expected.items()), 1):
        recomputed = descriptor(q, inputs[index]['words'])
        assert not recomputed['bounded'] and recomputed['descriptor'] == value
        exact = json.dumps([q, value], separators=(',', ':'))
        assert exact not in exact_values
        exact_values.add(exact)
        print(json.dumps(dict(independent_descriptors=completed, total=48)), flush=True)
    result = dict(status='PASS', source_sha256=sha(Path(__file__)),
        independent_algebra_sha256=sha(HERE / 'independent_audit.py'),
        normalizer_source_sha256=sha(HERE / 'normalize.cpp'), descriptor_source_sha256=sha(HERE / 'descriptor.cpp'),
        descriptor_binary_sha256=sha(HERE / 'descriptor'), profile_sha256=sha(profile_path),
        corpus_sha256=sha(CORPUS / 'corpus.json'), complete_seed_audit_sha256=sha(audit_path),
        numpy_version=np.__version__, physical_dimension=15, intrinsic_dimension_counts=dict(dimensions),
        bounded_by_q=dict(bounded), independent_singleton_descriptors=48,
        globally_separated_intrinsic15_through_length33=45,
        intrinsic14_singletons_only_within_maximal_unit32_stratum=3,
        proof='q<=k, r>=1, N=k+r<=floor(n/2). q15 at n<=33 forces k15 r1 N16; full-support rank1 H is unit and has even weight, so n32 only.',
        elapsed_seconds=time.monotonic() - start)
    destination = HERE / 'independent-descriptor-scope.json'
    assert not destination.exists()
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
