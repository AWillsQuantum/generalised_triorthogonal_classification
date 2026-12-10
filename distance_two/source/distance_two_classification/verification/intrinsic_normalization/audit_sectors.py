"""Independent finite-sector grouping, physical flag and exact width audit."""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from math import prod
from pathlib import Path
from audit_descriptor_scope import descriptor
from independent_audit import HERE, image, rank, sha
from independent_physical import physical_words

D2 = HERE.parents[1]
spec = importlib.util.spec_from_file_location('independent_schedule', D2 / 'baseline/projective_processing/verify.py')
width = importlib.util.module_from_spec(spec)
spec.loader.exec_module(width)


def read(path):
    return json.loads(path.read_bytes())


def audit(path):
    report = read(path)
    q = report['intrinsic_dimension']; n = 2 * (q + 1)
    assert report['schema'] == 'd2-maximum-intrinsic-sector-v1' and report['sector_complete']
    assert report['minimum_input_length'] == 1 and report['maximum_input_length'] == n + 1
    assert report['exact_distance'] == 2 and report['unresolved_physical_indices'] == []
    evidence = report['evidence']
    for relative, digest in evidence.items():
        assert sha(D2 / relative) == digest, relative
    corpus_path = next(D2 / p for p in evidence if p.endswith('/corpus.json'))
    corpus = read(corpus_path)
    input_path = corpus_path.parent / 'inputs.jsonl'
    assert sha(input_path) == corpus['inputs_sha256']
    inputs = [json.loads(line) for line in input_path.open()]
    raw_path = D2 / corpus['origin']
    raw_bytes = raw_path.read_bytes().splitlines(keepends=True)
    raw = [json.loads(line) for line in raw_bytes]; census = raw.pop()
    proof_path = raw_path.with_name(f'q{q:02}-ledger.proof.json'); proof = read(proof_path)
    assert sha(proof_path) == corpus['source_proof_sha256']
    assert sha(raw_path) == corpus['raw_sha256'] == proof['raw_sha256']
    assert sha(raw_path.with_name(f'q{q:02}-ledger.jsonl')) == proof['ledger_sha256']
    assert (proof['n'], proof['k'], proof['mass']) == (n, q, prod((1 << j) + 1 for j in range(1, n // 2)))
    assert proof['census'] == census
    if n == 32:
        audit_path = raw_path.with_name('independent-audit.json')
        seed_audit = read(audit_path)
        assert seed_audit['status'] == 'PASS' and seed_audit['native_proof_sha256'] == sha(proof_path)
    else:
        audit_path = D2 / 'verification/selfdual_descent/actual-audit.json'
        seed_audit = read(audit_path)
        assert seed_audit['status'] == 'PASS'
        independent = next(row for row in seed_audit['unit_levels'] if row['n'] == n and row['k'] == q)
        assert independent['proof_sha256'] == sha(proof_path) and independent['ledger_sha256'] == proof['ledger_sha256']
    assert report['complete_physical_flags'] == proof['orbits']
    assert len(inputs) == len(raw) == corpus['inputs'] == census['nonzero_representatives'] == report['projective_candidates']
    profile_path = next(D2 / p for p in evidence if p.endswith('-descriptor-profile.json'))
    profile = read(profile_path)
    assert profile['corpus_sha256'] == sha(corpus_path) and profile['inputs_sha256'] == sha(input_path)
    descriptors = {}; exact_descriptors = set()
    for group in profile['unbounded_groups']:
        value = profile['descriptors'][group['descriptor_sha256']]
        exact = json.dumps([group['q'], value], separators=(',', ':'))
        assert hashlib.sha256(exact.encode()).hexdigest() == group['descriptor_sha256']
        assert exact not in exact_descriptors
        exact_descriptors.add(exact)
        for index in group['indices']:
            assert index not in descriptors
            descriptors[index] = (group, value)
    parts = sorted(D2 / p for p in evidence if p.endswith('.jsonl') and '/part-' in p)
    local_build_path = HERE / 'build.json'
    remote_build_path = HERE / 'build-engaging/normalize.build.json'
    local_build, remote_build = read(local_build_path), read(remote_build_path)
    normalizer_review = read(HERE / 'independent-audit.json')
    assert normalizer_review['status'] == 'PASS'
    assert normalizer_review['source_sha256'] == local_build['code_sha256'] == remote_build['inputs']['source_sha256'] == sha(HERE / 'normalize.cpp')
    assert local_build['binary_sha256'] == normalizer_review['binary_sha256'] == sha(HERE / 'normalize')
    assert remote_build['binary_sha256'] == sha(HERE / 'build-engaging/normalize')
    allowed_workers = {(local_build['binary_sha256'], sha(local_build_path)),
                       (remote_build['binary_sha256'], sha(remote_build_path))}
    cross_replay = read(HERE / f'local-cross-replay-n{n}.json')
    assert cross_replay['passed'] and cross_replay['corpus_sha256'] == sha(corpus_path)
    assert cross_replay['local_worker_sha256'] == local_build['binary_sha256']
    assert cross_replay['parts'] == {part.name: sha(part) for part in parts}
    assert cross_replay['verifier_sha256'] == sha(HERE / 'replay_corpus.py')
    answers = {}; worker_pairs = set()
    for part in parts:
        receipt = read(part.with_suffix('.receipt.json'))
        identity = receipt['identity']
        assert receipt['complete'] and receipt['data_sha256'] == sha(part)
        assert identity['corpus_sha256'] == sha(corpus_path) and identity['input_sha256'] == sha(input_path)
        worker_pairs.add((identity['worker_sha256'], identity['build_sha256']))
        assert (identity['worker_sha256'], identity['build_sha256']) in allowed_workers
        entries = [json.loads(line) for line in part.open()]
        assert [i for i, _ in entries] == list(range(identity['part'], len(inputs), identity['parts']))
        assert receipt['rows'] == len(entries) and receipt['bounded'] == sum(row['bounded'] for _, row in entries)
        for index, answer in entries:
            assert index not in answers
            answers[index] = answer
    assert set(answers) == set(range(len(inputs)))
    assert {i for i, value in answers.items() if not value['bounded']} == set(descriptors)
    expected = defaultdict(list)
    intrinsic_counts = Counter()
    for index, (item, row) in enumerate(zip(inputs, raw, strict=True)):
        assert item['index'] == index and item['raw_record_sha256'] == hashlib.sha256(raw_bytes[index]).hexdigest()
        assert row['n'] == n and row['k'] == q and row['r'] == 1 and row['check_rows'] == [(1 << n) - 1]
        projective, dimension, _ = width.physical(row['logical_rows'], n)
        assert projective and dimension == row['intrinsic_k']
        assert row['d_Z'] == 2 and row['error_coefficient'] == n * (n - 1) // 2
        intrinsic_counts[dimension] += 1
        chosen = item['intrinsic_physical_rows']
        assert rank(chosen + row['logical_rows']) == q and len(chosen) == dimension
        assert physical_words(chosen) == item['words']
        value = answers[index]
        assert value['q'] == dimension
        if value['bounded']:
            assert image(dimension, item['words'], value['basis']) == value['words']
        else:
            assert 'basis' not in value and 'words' not in value
        if dimension != q:
            continue
        assert chosen == row['logical_rows']
        if value['bounded']:
            label = 'bounded-' + ''.join(f'{w:016x}' for w in value['words'])
        else:
            group, arrays = descriptors[index]
            if len(group['indices']) != 1:
                # A separate explicit equivalence packet must handle a tie.
                assert q == 14 and group['indices'] == [149, 266]
                packet = read(HERE / 'pair30-equivalence.json')
                assert packet['status'] == 'PASS' and packet['corpus_sha256'] == sha(corpus_path)
                assert image(q, packet['right_words'], packet['left_standard_basis_in_right_coordinates']) == packet['left_words']
                label = 'tie-' + group['descriptor_sha256']
            else:
                label = 'singleton-' + group['descriptor_sha256']
            # Independent complete array recomputation, not digest uniqueness.
            if n != 32:
                recomputed = descriptor(dimension, item['words'])
                assert not recomputed['bounded'] and recomputed['descriptor'] == arrays
        expected[label].append(index)
    assert intrinsic_counts[q] == report['physical_candidates_at_intrinsic_dimension']
    assert len(expected) == report['classified_output_classes'] == len(report['frontier'])
    observed = {}
    for candidate in report['frontier']:
        label = candidate['local_output_label']
        entries = candidate['physical_representatives']
        indices = [entry['index'] for entry in entries]
        # The q14 publisher may name the proved tie with a different local
        # prefix; its exact membership still determines the class uniquely.
        expected_label = next((name for name, members in expected.items() if members == indices), None)
        assert expected_label is not None and expected_label not in observed
        if not expected_label.startswith('tie-'):
            assert label == expected_label
        observed[expected_label] = indices
        assert candidate['n'] == n and candidate['N'] == candidate['w'] == q + 1
        width.replay_schedule(raw[indices[0]], candidate)
        for entry in entries:
            index = entry['index']
            if answers[index]['bounded']:
                assert entry['basis_in_physical_logicals'] == answers[index]['basis']
                assert entry['coefficient_words'] == answers[index]['words']
            elif len(descriptors[index][0]['indices']) == 1:
                assert entry['descriptor_sha256'] == descriptors[index][0]['descriptor_sha256']
                assert entry['coefficient_words'] == inputs[index]['words']
            else:
                assert image(q, inputs[index]['words'], entry['basis_in_physical_logicals']) == entry['coefficient_words'] == inputs[149]['words']
    assert observed == dict(expected)
    return dict(status='PASS', sector_sha256=sha(path), n=n, intrinsic_dimension=q, maximum_length=n + 1,
        complete_physical_flags=proof['orbits'], projective_flags=len(inputs), intrinsic_dimension_counts=dict(intrinsic_counts),
        exact_output_classes=len(expected), physical_candidates=intrinsic_counts[q], widths_replayed=len(observed),
        independent_seed_audit_sha256=sha(audit_path), normalizer_workers_and_builds=sorted(worker_pairs),
        cross_platform_full_key_replay_sha256=sha(HERE / f'local-cross-replay-n{n}.json'),
        full_scope_proof='q<=k and k+r<=floor(n/2), r>=1; full-support rank1 check is even-weight unit.',
        width_proof='Independent literal row lifetime and prefix/suffix rank profiles equal q+1; universal final-cut lower bound.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sectors', nargs='+', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    output = dict(status='PASS', source_sha256=sha(Path(__file__)),
        independent_tensor_algebra_sha256=sha(HERE / 'independent_audit.py'),
        independent_descriptor_algebra_sha256=sha(HERE / 'audit_descriptor_scope.py'),
        independent_width_verifier_sha256=sha(Path(width.__file__)), sectors=[audit(path) for path in args.sectors])
    args.output.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output))


if __name__ == '__main__':
    main()
