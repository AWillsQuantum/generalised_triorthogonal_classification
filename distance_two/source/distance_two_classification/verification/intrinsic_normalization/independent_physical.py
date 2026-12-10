"""Replay actual RM and n32 catalogue witnesses without producer replay code."""
import json
from pathlib import Path
import random
from independent_audit import HERE, image, intrinsic, native, rank, sha, tensor, terms, changed

D2 = HERE.parents[1]


def physical_words(rows):
    bits = [(rows[a] & rows[b] & rows[c]).bit_count() % 2 for a, b, c in terms(len(rows))]
    return [sum(v << j for j, v in enumerate(bits[start:start+64])) for start in range(0, len(bits), 64)]


def run():
    fixture = D2 / 'verification/selfdual_descent/n32-rm2-fixture.json'
    early = D2 / 'verification/selfdual-seeds/n32/early-intrinsic15-projective.jsonl'
    raw = [json.loads(fixture.read_bytes()), *[json.loads(line) for line in early.open()]]
    rng = random.Random(2026120933)
    inputs, systems = [], []
    for row in raw:
        rows = row['logical_rows']; q = len(rows)
        assert rank([*rows, (1 << row['n']) - 1]) == q + 1
        words = physical_words(rows)
        assert intrinsic(tensor(q, words)) == q == 15
        systems.append(words)
        inputs.extend([(q, words), (q, image(q, words, changed(q, rng))), (q, image(q, words, changed(q, rng)))])
    outputs = native(HERE / 'normalize', inputs)
    for index, ((q, words), answer) in enumerate(zip(inputs, outputs, strict=True)):
        first = outputs[index // 3 * 3]
        assert answer['bounded'] == first['bounded']
        if answer['bounded']:
            assert answer['words'] == first['words'] == image(q, words, answer['basis'])
    old = json.loads((HERE / 'rm15-replay.json').read_bytes())['records'][0]['canonical']
    assert outputs[0]['words'] == old['words'] == image(15, systems[0], old['basis'])
    # A complete latest frontier retains at least one representative of every
    # older output class. Check that fact explicitly, not merely by row count.
    registry = json.loads((HERE / 'through27-translation.json').read_bytes())['classes']
    historical = []
    for path in sorted((D2 / 'results').glob('frontier-through*.json')):
        suffix = path.stem.removeprefix('frontier-through')
        if not suffix.isdecimal():
            continue
        cutoff = int(suffix)
        if cutoff > 27:
            continue
        document = json.loads(path.read_bytes())
        rows = document.get('protocols', document.get('frontier', []))
        assert rows
        identifiers = {row['output_id'] for row in rows}
        assert identifiers <= registry.keys(), (path, identifiers - registry.keys())
        historical.append(dict(path=str(path.relative_to(D2)), sha256=sha(path), classes=len(identifiers)))
    result = dict(status='PASS', source_sha256=sha(Path(__file__)), normalizer_sha256=sha(HERE / 'normalize'),
        independent_algebra_sha256=sha(HERE / 'independent_audit.py'), fixture_sha256=sha(fixture),
        catalogue_examples_sha256=sha(early), cases=outputs, historical_frontiers_covered=historical,
        historical_registry_sha256=sha(HERE / 'through27-translation.json'))
    destination = HERE / 'independent-physical-audit.json'
    assert not destination.exists()
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status='PASS', physical_fixtures=4, basis_inputs=len(inputs),
        prior_frontiers=len(historical), primal_points=[outputs[i * 3]['primal_points'] for i in range(4)])))


if __name__ == '__main__':
    run()
