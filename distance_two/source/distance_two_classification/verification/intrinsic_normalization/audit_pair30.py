"""Verify an explicit GL(14,2) witness for n30 catalogue indices149 and266."""
import json
from pathlib import Path
from independent_audit import HERE, image, rank, sha
from independent_physical import physical_words

D2 = HERE.parents[1]
CORPUS = D2 / 'staging/intrinsic-input-n30k14-b03dc5ffd63a3489'


def solve(basis, target):
    pivots = {}
    for j, value in enumerate(basis):
        coefficients = 1 << j
        while value:
            bit = (value & -value).bit_length() - 1
            if bit not in pivots:
                pivots[bit] = value, coefficients
                break
            old, selection = pivots[bit]
            value ^= old
            coefficients ^= selection
        assert value
    coefficients = 0
    while target:
        bit = (target & -target).bit_length() - 1
        value, selection = pivots[bit]
        target ^= value
        coefficients ^= selection
    return coefficients


def combine(basis, selection):
    value = 0
    for j, vector in enumerate(basis):
        if selection >> j & 1:
            value ^= vector
    return value


def main():
    metadata = json.loads((CORPUS / 'corpus.json').read_bytes())
    assert metadata['inputs_sha256'] == sha(CORPUS / 'inputs.jsonl')
    corpus = [json.loads(line) for line in (CORPUS / 'inputs.jsonl').open()]
    raw_path = D2 / metadata['origin']
    assert sha(raw_path) == metadata['raw_sha256']
    raw = [json.loads(line) for line in raw_path.open()]
    native_path = HERE / 'pair30-pointed-result.jsonl'
    outputs = [json.loads(line) for line in native_path.open()]
    assert len(outputs) == 2 and outputs[0]['rare_signature'] == outputs[1]['rare_signature']
    canonical = outputs[0]['cases'][0]['words']
    for index, output in zip((149, 266), outputs, strict=True):
        row = corpus[index]
        assert row['index'] == index and row['physical_k'] == output['q'] == 14
        assert physical_words(row['intrinsic_physical_rows']) == row['words']
        assert row['intrinsic_physical_rows'] == raw[index]['logical_rows']
        assert len(output['cases']) == 6
        for case in output['cases']:
            assert len(case['basis']) == rank(case['basis']) == 14
            assert image(14, row['words'], case['basis']) == case['words'] == canonical
    left, right = (corpus[i]['words'] for i in (149, 266))
    left_basis, right_basis = (output['cases'][0]['basis'] for output in outputs)
    direct = [combine(right_basis, solve(left_basis, 1 << j)) for j in range(14)]
    inverse = [combine(left_basis, solve(right_basis, 1 << j)) for j in range(14)]
    assert rank(direct) == rank(inverse) == 14
    assert image(14, right, direct) == left and image(14, left, inverse) == right
    assert [combine(inverse, value) for value in direct] == [1 << j for j in range(14)]
    result = dict(schema='d2-explicit-intrinsic-equivalence-v1', status='PASS', q=14,
        left_index=149, right_index=266, physical_n=30, physical_k=14,
        corpus_sha256=sha(CORPUS / 'corpus.json'), inputs_sha256=sha(CORPUS / 'inputs.jsonl'),
        raw_sha256=sha(raw_path), source_proof_sha256=metadata['source_proof_sha256'],
        native_result_sha256=sha(native_path), native_build_sha256=sha(HERE / 'pair30-pointed.build.json'),
        normalizer_source_sha256=sha(HERE / 'normalize.cpp'),
        pointed_source_sha256=sha(HERE / 'pair30_pointed.cpp'),
        independent_verifier_sha256=sha(Path(__file__)), independent_tensor_algebra_sha256=sha(HERE / 'independent_audit.py'),
        left_words=left, right_words=right, common_words=canonical,
        left_canonical_basis_in_left_coordinates=left_basis,
        right_canonical_basis_in_right_coordinates=right_basis,
        left_standard_basis_in_right_coordinates=direct,
        right_standard_basis_in_left_coordinates=inverse,
        meaning='F maps each left standard basis vector to the listed right vector; T_right(Fx,Fy,Fz)=T_left(x,y,z).',
        verification='Both directions of the full tensor coefficient identity, all repeated slots, basis rank and inverse composition independently checked.',
        scope='Explicit equivalence proof; the common pointed tensor words are not silently substituted for existing output IDs.')
    destination = HERE / 'pair30-equivalence.json'
    assert not destination.exists()
    destination.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status='PASS', q=14, left_index=149, right_index=266,
        direct_basis=direct, inverse_basis=inverse, canonical_basis_replays=12)))


if __name__ == '__main__':
    main()
