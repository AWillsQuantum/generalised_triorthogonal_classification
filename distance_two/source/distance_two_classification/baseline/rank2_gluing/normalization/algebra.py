"""Independent coefficient algebra and old exact-canonicalizer adversarial audit."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import time

HERE = Path(__file__).resolve().parent
ENV = dict(os.environ, DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(rows):
    pivots = {}
    for v in rows:
        while v:
            j = (v & -v).bit_length() - 1
            if j not in pivots:
                pivots[j] = v
                break
            v ^= pivots[j]
    return len(pivots)


def terms(q):
    for c in range(q):
        yield c, c, c
        for a in range(c):
            yield a, a, c
        for a in range(c):
            for b in range(a + 1, c):
                yield a, b, c


def tensor(q, words):
    table = [[0] * q for _ in range(q)]
    for index, triple in enumerate(terms(q)):
        if not (words[index // 64] >> (index % 64)) & 1:
            continue
        all_triples = set(itertools.permutations(triple))
        if len(set(triple)) == 2:
            a, c = sorted(set(triple))
            all_triples.update(itertools.permutations((a, c, c)))
        for a, b, c in all_triples:
            table[a][b] ^= 1 << c
    return table


def intrinsic(table):
    q = len(table)
    return rank(sum(v << (q * j) for j, v in enumerate(row)) for row in table)


def image(q, words, basis):
    assert len(basis) == q and rank(basis) == q and all(0 < v < 1 << q for v in basis)
    table = tensor(q, words)
    product = [[0] * q for _ in range(q)]
    for i, x in enumerate(basis):
        for j, y in enumerate(basis):
            covector = 0
            for a in range(q):
                if x >> a & 1:
                    for b in range(q):
                        if y >> b & 1:
                            covector ^= table[a][b]
            product[i][j] = covector
    bits = [(product[a][b] & basis[c]).bit_count() % 2 for a, b, c in terms(q)]
    return [sum(bit << j for j, bit in enumerate(bits[start:start + 64]))
            for start in range(0, len(bits), 64)]


def changed(q, rng):
    basis = [1 << j for j in range(q)]
    if q > 1:
        for _ in range(q * 7):
            i, j = rng.sample(range(q), 2)
            basis[i] ^= basis[j]
    rng.shuffle(basis)
    return basis


def native(executable, inputs):
    payload = ''.join(' '.join(map(str, [q, *words])) + '\n' for q, words in inputs)
    completed = subprocess.run([str(executable)], input=payload, text=True, capture_output=True,
        check=True, timeout=600, env=ENV)
    result = [json.loads(line) for line in completed.stdout.splitlines()]
    assert len(result) == len(inputs)
    return result


def main():
    begun = time.monotonic()
    source = sha(HERE / 'normalize.cpp')
    binary = sha(HERE / 'normalize')
    rng = random.Random(2026120917)
    inputs, exhaustive = [], {}
    for q in range(1, 5):
        count = 0
        for word in range(1 << len(list(terms(q)))):
            if intrinsic(tensor(q, [word])) == q:
                inputs.append((q, [word])); count += 1
        exhaustive[q] = count
    for q in (5, 6):
        bits = len(list(terms(q)))
        count = 0
        while count < 120:
            word = rng.getrandbits(bits)
            if intrinsic(tensor(q, [word])) == q:
                inputs.append((q, [word])); count += 1
    results = native(HERE / 'normalize', inputs)
    old = native(HERE / 'independent-legacy', inputs)
    to_old, from_old = {}, {}
    for (q, words), answer, legacy in zip(inputs, results, old, strict=True):
        assert answer['bounded'] and answer['q'] == q
        assert image(q, words, answer['basis']) == answer['words']
        key, prior = (q, tuple(answer['words'])), (q, tuple(legacy))
        assert to_old.setdefault(key, prior) == prior
        assert from_old.setdefault(prior, key) == key
    print(json.dumps(dict(low_dimensional_tensors=len(inputs), distinct_classes=len(to_old))), flush=True)
    # Whole legacy translation set: replay all recorded abstract bases with an
    # independent tensor decoder, including repeated-index coefficients.
    registry = json.loads((HERE / 'through27-translation.json').read_bytes())
    classes = registry['classes']
    fallback = []
    for name, record in classes.items():
        encoded = name.split('_', 1)[1]
        words = [int(encoded[i:i + 16], 16) for i in range(0, len(encoded), 16)]
        q = record['q']
        if record['branch'] == 'bounded':
            assert image(q, words, record['legacy_basis']) == record['words']
        else:
            assert record['branch'] == 'canonical legacy fallback' and record['words'] == words
            fallback.append((q, words))
    # Every fallback is tested in six new bases.  The bounded/fallback branch
    # must itself be invariant; an unresolved fallback never supplies a key.
    high_inputs, families = [], []
    for q, words in fallback:
        start = len(high_inputs)
        high_inputs.append((q, words))
        high_inputs.extend((q, image(q, words, changed(q, rng))) for _ in range(6))
        families.append((start, len(high_inputs), False))
    # Mixed repeated-index tensors and alternating forms, including multiword
    # input and nontrivial rare-rank refinement in dimensions beyond six.
    for q in range(7, 17):
        count = len(list(terms(q)))
        for alternating in (False, True):
            while True:
                value = rng.getrandbits(count)
                if alternating:
                    for i, term in enumerate(terms(q)):
                        if len(set(term)) != 3:
                            value &= ~(1 << i)
                words = [(value >> i) & ((1 << 64) - 1) for i in range(0, count, 64)]
                if intrinsic(tensor(q, words)) == q:
                    break
            start = len(high_inputs)
            high_inputs.extend([(q, words), (q, image(q, words, changed(q, rng)))])
            families.append((start, len(high_inputs), None))
    high = native(HERE / 'normalize', high_inputs)
    for start, stop, bounded in families:
        baseline = high[start]
        for i in range(start, stop):
            answer = high[i]
            excluded = {'basis', 'checked_bliss_peak_words'}
            assert {k: v for k, v in answer.items() if k not in excluded} == {
                k: v for k, v in baseline.items() if k not in excluded}
            if bounded is not None:
                assert answer['bounded'] == bounded
            if answer['bounded']:
                q, words = high_inputs[i]
                assert answer['words'] == image(q, words, answer['basis'])
            else:
                assert 'words' not in answer and 'basis' not in answer
    malformed = ['0 1\n', '17 1\n', '3 0\n', '3 128\n', '3 1 0\n', '3 nope\n']
    for payload in malformed:
        completed = subprocess.run([str(HERE / 'normalize')], input=payload, text=True,
            capture_output=True, timeout=10, env=ENV)
        assert completed.returncode != 0
    assert source == sha(HERE / 'normalize.cpp') and binary == sha(HERE / 'normalize')
    output = dict(status='PASS', source_sha256=source, binary_sha256=binary,
        verifier_sha256=sha(Path(__file__)), legacy_oracle_build_sha256=sha(HERE / 'independent-legacy.build.json'),
        exhaustive_radical_free_counts=exhaustive, total_exact_old_comparisons=len(inputs),
        exact_class_bijection=len(to_old), historical_abstract_basis_replays=len(classes) - len(fallback),
        historical_fallback_classes=len(fallback), new_GL_basis_inputs=len(high_inputs),
        malformed_or_radical_inputs_rejected=len(malformed), elapsed_seconds=time.monotonic() - begun)
    destination = HERE / 'independent-audit.json'
    assert not destination.exists()
    destination.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output))


if __name__ == '__main__':
    main()
