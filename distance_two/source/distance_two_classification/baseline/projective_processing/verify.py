"""Independent replay of a grouped projective-descent task receipt.

Two caller-supplied hashes are trust roots: the scheduled task specification and
the independently produced recursive ancestry audit.  This verifier checks all
files named by that audit and producer proofs, then independently replays every
tensor quotient basis and physical schedule.  It never invents an all-isotropic
census from projective-only enumeration.  Canonicality itself is supplied by the
audited, hash-bound tensor executable; explicit basis replay proves equivalence.
"""
import argparse
from itertools import combinations_with_replacement
import hashlib
import json
from math import factorial, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
ROOT = HERE.parents[2]


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def rank(words):
    pivots = {}
    for word in words:
        require(type(word) is int and word >= 0, 'Invalid binary vector')
        while word:
            p = (word & -word).bit_length() - 1
            if p not in pivots:
                pivots[p] = word
                break
            word ^= pivots[p]
    return len(pivots)


def physical(rows, n):
    unit = (1 << n) - 1
    require(all(type(v) is int and 0 < v <= unit for v in rows), 'Physical row outside length')
    require(rank([unit, *rows]) == len(rows) + 1, 'Dependent physical generators')
    require(all((a & b).bit_count() % 2 == 0
                for a, b in combinations_with_replacement([unit, *rows], 2)), 'Unit isotropy fails')
    labels = [sum(((row >> j) & 1) << i for i, row in enumerate(rows)) for j in range(n)]
    projective = len(set(labels)) == n
    pairs = [a & b for a, b in combinations_with_replacement(rows, 2)]
    dimension = rank(sum(((row & pair).bit_count() % 2) << j for j, pair in enumerate(pairs))
                     for row in rows)
    return projective, dimension, labels


def replay_basis(raw, basis, dimension, words):
    rows = raw['logical_rows']
    require(type(dimension) is int and dimension == raw['intrinsic_k'] and dimension > 0,
            'Incorrect intrinsic dimension')
    require(len(basis) == dimension and all(type(v) is int and 0 < v < (1 << len(rows)) for v in basis),
            'Invalid quotient basis')
    transformed = []
    for vector in basis:
        value = 0
        for j, row in enumerate(rows):
            if vector >> j & 1:
                value ^= row
        transformed.append(value)
    pairs = [a & b for a, b in combinations_with_replacement(rows, 2)]
    images = [sum(((value & pair).bit_count() % 2) << j for j, pair in enumerate(pairs))
              for value in transformed]
    require(rank(images) == dimension, 'Basis is dependent modulo the tensor radical')
    bits = []
    for j, value in enumerate(transformed):
        bits.append(value.bit_count() % 2)
        bits.extend((value & prior).bit_count() % 2 for prior in transformed[:j])
        bits.extend((value & transformed[a] & transformed[b]).bit_count() % 2
                    for a in range(j) for b in range(a + 1, j))
    encoded = [sum(bit << j for j, bit in enumerate(bits[i:i + 64]))
               for i in range(0, len(bits), 64)]
    require(all(type(v) is int and 0 <= v < (1 << 64) for v in words)
            and encoded == words and any(words), 'Tensor coefficient replay failed')


def replay_schedule(raw, candidate):
    n, k = raw['n'], raw['k']
    original = [*raw['logical_rows'], *raw['check_rows']]
    strings = [format(v, f'0{n}b')[::-1] for v in original]
    require(candidate['generator_matrix_rows'] == strings, 'Physical matrix changed')
    require(candidate['N'] == candidate['w'] == k + 1, 'Incorrect unit-check footprint')
    schedule = candidate['schedule']
    order = schedule['order_1based']
    require(sorted(order) == list(range(1, n + 1)), 'Invalid column order')
    executable = schedule['rows_in_execution_order']
    require(len(executable) == k + 1 and all(len(s) == n and set(s) <= {'0', '1'} for s in executable),
            'Invalid execution rows')
    working = [int(s[::-1], 2) for s in executable]
    permuted = [sum(((v >> (column - 1)) & 1) << j for j, column in enumerate(order)) for v in original]
    require(rank(working) == k + 1 and rank(working + permuted) == k + 1
            and working[k:] == [(1 << n) - 1], 'Execution changed the physical flag')
    intervals = [((v & -v).bit_length(), n if i < k else v.bit_length()) for i, v in enumerate(working)]
    live = [sum(a <= j <= b for a, b in intervals) for j in range(1, n + 1)]
    require(live == schedule['live_rows'] and max(live) == schedule['width'] == k + 1,
            'Literal schedule peak is wrong')
    prefix, suffix = 0, (1 << n) - 1
    for j, column in enumerate(order):
        prefix |= 1 << (column - 1)
        predicted = rank(v & prefix for v in original) + rank(v & suffix for v in original[k:]) - 1
        require(predicted == live[j], 'Schedule rank profile is wrong')
        suffix ^= 1 << (column - 1)
    # Any order's final active rotation has rank(R_prefix)=k+1 and
    # rank(H_suffix)=1.  Hence k+1 is also an order-independent lower bound.


def audit_chain(raw_dir, task, seed_path, audit_path, expected_audit, inventory):
    def bound(path, digest=None):
        actual = sha(path)
        if digest is not None:
            require(actual == digest, f'Changed evidence: {path}')
        inventory[str(path.resolve())] = actual
        return actual
    bound(audit_path, expected_audit)
    audit = read(audit_path)
    verifier = D2 / 'verification/selfdual_descent/audit_projective_chain_v2.py'
    require(audit['status'] == 'PASS' and audit['source_sha256'] == bound(verifier), 'Unrecognized ancestry audit')
    n, k = task['n'], task['k']
    require([x['k'] for x in audit['levels']] == list(range(n // 2 - 1, k - 1, -1))
            and all(x['n'] == n for x in audit['levels']), 'Incomplete ancestry audit')
    bound(seed_path, audit['full_seed_sha256'])
    seed_proof_path = seed_path.with_suffix('.proof.json')
    bound(seed_proof_path)
    seed_proof = read(seed_proof_path)
    parent = lines(seed_path)
    require(seed_proof['n'] == n and seed_proof['k'] == n // 2 - 1
            and seed_proof['ledger_sha256'] == sha(seed_path), 'Wrong full maximal seed')
    require(sum(x['orbit_size'] for x in parent) == seed_proof['mass']
            == prod((1 << j) + 1 for j in range(1, n // 2)), 'Full maximal seed mass fails')
    parent_path = seed_path
    for audited in audit['levels']:
        level_k = audited['k']
        ledger = raw_dir / f'q{level_k:02}-ledger.jsonl'
        proof_path = ledger.with_suffix('.proof.json')
        bound(ledger, audited['ledger_sha256'])
        bound(proof_path, audited['proof_sha256'])
        proof = read(proof_path)
        require(proof['schema'] == 'd2-projective-descent-complete-v1'
                and (proof['n'], proof['k'], proof['check_rows']) == (n, level_k, [(1 << n) - 1]),
                'Wrong projective producer scope')
        domain = proof['domain']
        source = domain['source']
        require(source['ledger_sha256'] == sha(parent_path)
                and source['proof_sha256'] == sha(parent_path.with_suffix('.proof.json')),
                'Broken recursive producer link')
        if level_k == n // 2 - 1:
            require(domain['mode'] == 'seed' and source['source_k'] == level_k
                    and not source['source_projective_only'], 'Wrong maximal seed mode')
            incidence = divisor = None
            expected_mass = sum(row['orbit_size'] for row in parent if physical(row['logical_rows'], n)[0])
        else:
            require(domain['mode'] == 'down' and source['source_k'] == level_k + 1
                    and source['source_projective_only'], 'Wrong descent mode')
            incidence = 0
            for row in parent:
                projective, _, labels = physical(row['logical_rows'], n)
                require(projective, 'Nonprojective parent in projective descent')
                forbidden = {x ^ y for i, x in enumerate(labels) for y in labels[i + 1:]}
                incidence += row['orbit_size'] * ((1 << len(row['logical_rows'])) - 1 - len(forbidden))
            divisor = (1 << (n - 2 - 2 * level_k)) - 1
            require(divisor > 0 and incidence % divisor == 0, 'Projective incidence is not integral')
            expected_mass = incidence // divisor
        require(proof['weighted_parent_incidence'] == incidence and proof['child_upper_extension_count'] == divisor
                and proof['expected_projective_mass'] == expected_mass and proof['input_orbits'] == len(parent),
                'Incorrect projective incidence accounting')
        combined, start = {}, 0
        for part in proof['parts']:
            output_path, receipt_path = raw_dir / part['output'], raw_dir / part['receipt']
            bound(output_path, part['output_sha256'])
            bound(receipt_path, part['receipt_sha256'])
            receipt = read(receipt_path)
            identity = receipt['inputs']
            require(receipt['output_sha256'] == sha(output_path) and identity['domain'] == domain
                    and identity['start'] == start and identity['count'] > 0, 'Broken producer chunk range')
            batch = parent[start:start + identity['count']]
            require(len(batch) == identity['count'], 'Chunk extends past its parent')
            start += len(batch)
            payload = ''.join(' '.join(map(str, row['logical_rows'])) + '\n' for row in batch)
            require(hashlib.sha256(payload.encode()).hexdigest() == identity['payload_sha256'], 'Changed parent payload')
            entries = lines(output_path)
            footer = entries.pop()
            require(footer['kind'] == 'projective_complete' and footer['input_orbits'] == len(batch)
                    and footer['distinct_projective_orbits'] == len(entries), 'Incomplete producer chunk')
            for entry in entries:
                key = tuple(entry['key'])
                old = combined.setdefault(key, entry)
                require(old['orbit_size'] == entry['orbit_size'], 'Contradictory orbit weights')
        require(start == len(parent), 'Parent range coverage has a gap')
        rows = lines(ledger)
        require(rows == [combined[key] for key in sorted(combined)], 'Merged ledger differs from producer chunks')
        require(len(rows) == proof['projective_orbits'] == audited['projective_orbits']
                and sum(x['orbit_size'] for x in rows) == proof['projective_mass']
                == audited['projective_mass'] == expected_mass, 'Projective census differs from audited census')
        extracted = []
        for row in rows:
            require(row['kind'] == 'projective_orbit' and len(row['logical_rows']) == level_k
                    and row['orbit_size'] > 0 and row['orbit_size'] * row['automorphism_order'] == factorial(n),
                    'Invalid projective orbit record')
            projective, intrinsic, _ = physical(row['logical_rows'], n)
            require(projective, 'Nonprojective row retained')
            if intrinsic:
                extracted.append(dict(kind='raw_candidate', n=n, k=level_k, r=1, intrinsic_k=intrinsic,
                    d_Z=2, error_coefficient=n * (n - 1) // 2, orbit_size=row['orbit_size'],
                    logical_rows=row['logical_rows'], check_rows=[(1 << n) - 1]))
        raw_path = raw_dir / f'q{level_k:02}-raw.jsonl'
        bound(raw_path, proof['raw_sha256'])
        parsed = lines(raw_path)
        census = parsed.pop()
        expected = dict(kind='projective_census', coverage='all_projective_unit_isotropic_orbits',
            n=n, k=level_k, r=1, quotient_dimension=n - 2, projective_representatives=len(rows),
            weighted_projective=expected_mass, nonzero_representatives=len(extracted),
            weighted_nonzero=sum(row['orbit_size'] for row in extracted))
        require(parsed == extracted and census == proof['census'] == expected, 'Raw projective extraction failed')
        parent, parent_path = rows, ledger
    return parsed, census, proof


def verify(*, raw, spec, full_seed, campaign, group, tensor, ancestry_audit,
           expected_spec_sha256, expected_ancestry_sha256):
    inventory = {}
    def bound(path, expected=None):
        digest = sha(path)
        require(expected is None or digest == expected, f'Changed bound artifact: {path}')
        inventory[str(path.resolve())] = digest
        return digest
    bound(spec, expected_spec_sha256)
    specification = read(spec)
    task = specification['task']
    n, k = task['n'], task['k']
    require(n % 2 == 0 and 8 <= n <= 32 and 1 <= k <= min(13, n // 2 - 1)
            and task['r'] == 1 and task['check_rows'] == [(1 << n) - 1]
            and task['supported'] and type(task['index']) is int and task['index'] >= 0, 'Unsupported task')
    records, census, proof = audit_chain(raw, task, full_seed, ancestry_audit, expected_ancestry_sha256, inventory)
    directory = campaign / f'grouped-unit-q{k:02}'
    input_path, group_path = directory / 'inputs.json', directory / 'groups.json'
    bound(input_path); bound(group_path)
    inputs, groups = read(input_path), read(group_path)
    require(inputs['spec'] == specification and inputs['ledger_proof_sha256'] == sha(raw / f'q{k:02}-ledger.proof.json')
            and inputs['raw_sha256'] == sha(raw / f'q{k:02}-raw.jsonl'), 'Wrong processing inputs')
    for name, binary in (('group', group), ('tensor', tensor)):
        build = binary.with_suffix('.build.json')
        require(inputs['builds'][name] == dict(binary_sha256=bound(binary), build_sha256=bound(build))
                and read(build)['binary_sha256'] == sha(binary), 'Wrong canonical executable/build')
    expected_source_fields = {
        'driver_sha256': D2 / 'baseline/selfdual_descent/grouped_unit.py',
        'group_replay_sha256': D2 / 'verification/spanning_tensor/prove_groups.py',
        'tensor_replay_sha256': D2 / 'baseline/selfdual_descent/unit_tensor.py',
        'ledger_reader_sha256': D2 / 'baseline/selfdual_descent/unit_level.py',
        'width_sha256': ROOT / 'research/verification/width.py',
    }
    for field, path in expected_source_fields.items():
        bound(path, inputs[field])
    claim = inputs['projective_claim']
    require('independent_ancestry' not in claim, 'Compute identity unexpectedly binds later audit')
    expected_claim = dict(schema='d2-projective-task-coverage-v1', scope='all_projective_unit_isotropic_orbits',
        ledger_sha256=sha(raw / f'q{k:02}-ledger.jsonl'), ledger_proof_sha256=sha(raw / f'q{k:02}-ledger.proof.json'),
        raw_sha256=sha(raw / f'q{k:02}-raw.jsonl'), maximal_full_seed_sha256=sha(full_seed),
        projective_orbits=census['projective_representatives'], projective_mass=census['weighted_projective'],
        spec_sha256=sha(spec), task=task, domain_sha256=specification['domain_sha256'], adapter_sources=claim['adapter_sources'])
    require(claim == expected_claim, 'Projective compute claim differs')
    expected_adapter_sources = {
        'distance_two_classification/baseline/projective_processing/adapter.py',
        'distance_two_classification/baseline/selfdual_descent/grouped_unit.py',
        'distance_two_classification/baseline/selfdual_descent/unit_tensor.py',
        'distance_two_classification/baseline/selfdual_descent/unit_level.py',
        'distance_two_classification/baseline/staged_production/process_control.py',
        'distance_two_classification/baseline/staged_production/candidate.py',
        'distance_two_classification/baseline/staged_production/raw_stage.py',
        'distance_two_classification/baseline/run.py',
        'distance_two_classification/verification/spanning_tensor/prove_groups.py',
        'distance_two_classification/baseline/grouped_levels/common.py',
        'research/verification/width.py', 'code/code/protocol_checks.py', 'code/code/space_codec.py'}
    require(set(claim['adapter_sources']) == expected_adapter_sources, 'Incomplete adapter provenance')
    for relative, digest in claim['adapter_sources'].items():
        bound(ROOT / relative, digest)
    members = groups['members']
    anchors = {int(i): value for i, value in groups['anchors'].items()}
    require(len(anchors) == len(groups['anchors']) and len(members) == len(records)
            and set(anchors) == {member[0] for member in members}, 'Incomplete group partition')
    for i, (record, (anchor, basis)) in enumerate(zip(records, members, strict=True)):
        require(type(anchor) is int and 0 <= anchor <= i and members[anchor][0] == anchor, 'Invalid anchor index')
        key = anchors[anchor]
        replay_basis(record, basis, key['dimension'], key['key'])
    shards = inputs['shards']
    require(type(shards) is int and shards > 0, 'Invalid shard count')
    canonical, parts = {}, {}
    for shard in range(shards):
        path = directory / f'anchors-{shard:03}.jsonl'
        parts[path.name] = bound(path)
        for i, output in lines(path):
            require(type(i) is int and i in anchors and i % shards == shard and i not in canonical,
                    'Duplicate, missing, or misplaced canonical anchor')
            dimension = output['intrinsic_k']
            scheme = ('lexicographic' if dimension <= 6 else 'pairing-product-graph-v1'
                      if dimension <= 11 else 'line-product-graph-v2')
            require(output['canonicalization'] == scheme and output['witness']['replay_verified'] is True,
                    'Wrong canonicalization scheme')
            replay_basis(records[i], output['witness']['basis_in_logical_rows'], dimension, output['output_words'])
            canonical[i] = output
    require(set(canonical) == set(anchors), 'Incomplete canonical anchor coverage')
    result_path = campaign / f'task-{task["index"]:06d}-orbits.json'
    bound(result_path)
    result = read(result_path)
    require(result['schema'] == 'd2-logical-task-result-v1', 'Unknown task result schema')
    expected_inputs = dict(task=task, domain_sha256=specification['domain_sha256'], mode='orbits',
        worker_sha256=proof['domain']['worker_sha256'], execution=dict(kind='projective-descent-grouped-unit-v1',
        tensor_worker_sha256=sha(tensor)))
    require(result['inputs'] == expected_inputs and result['census'] == census
            and result['worker_stdout_sha256'] == sha(raw / f'q{k:02}-raw.jsonl'), 'Final task scope differs')
    evidence = dict(claim, independent_ancestry=dict(audit_sha256=sha(ancestry_audit),
        verifier_sha256=sha(D2 / 'verification/selfdual_descent/audit_projective_chain_v2.py')))
    require(result['projective_evidence'] == evidence, 'Final projective evidence differs')
    descent = result['descent_evidence']
    require(descent['inputs_sha256'] == sha(input_path) and descent['groups_sha256'] == sha(group_path)
            and descent['parts'] == parts and descent['anchors'] == len(anchors), 'Processing evidence is incomplete')
    require(len(result['candidates']) == len(records), 'Physical candidate coverage is incomplete')
    for record, member, candidate in zip(records, members, result['candidates'], strict=True):
        output = canonical[member[0]]
        dimension, words, scheme = output['intrinsic_k'], output['output_words'], output['canonicalization']
        output_id = ('Q' if scheme == 'lexicographic' else 'GQ') + str(dimension) + '_' + ''.join(f'{w:016x}' for w in words)
        require(all(candidate[name] == value for name, value in record.items() if name != 'kind')
                and candidate['kind'] == 'candidate' and candidate['output_words'] == words
                and candidate['canonicalization'] == scheme and candidate['output_id'] == output_id,
                'Final candidate differs from raw flag or canonical anchor')
        replay_schedule(record, candidate)
    # Logical locations make certificates relocatable with their explicit CLI
    # roots.  No evidence dependency is identified only by an absolute path.
    exact = {str(path.resolve()): name for name, path in (
        ('spec', spec), ('ancestry_audit', ancestry_audit), ('full_seed', full_seed),
        ('group_binary', group), ('tensor_binary', tensor))}
    roots = sorted(((raw.resolve(), 'raw'), (campaign.resolve(), 'campaign'),
                    (full_seed.parent.resolve(), 'full_seed_dir'), (group.parent.resolve(), 'group_build'),
                    (tensor.parent.resolve(), 'tensor_build'), (ROOT.resolve(), 'source')),
                   key=lambda pair: len(pair[0].parts), reverse=True)
    portable = {}
    for absolute, digest in inventory.items():
        label = exact.get(absolute)
        if label is None:
            path = Path(absolute)
            for directory, name in roots:
                if path.is_relative_to(directory):
                    label = name + '/' + str(path.relative_to(directory))
                    break
        require(label is not None and label not in portable, 'Ambiguous evidence location')
        portable[label] = digest
    return dict(schema='d2-projective-processing-verification-v1', status='PASS',
        scope='all_projective_unit_isotropic_orbits', all_isotropic_census_claimed=False,
        spec_sha256=sha(spec), task=task, domain_sha256=specification['domain_sha256'],
        result_sha256=sha(result_path), ancestry_audit_sha256=sha(ancestry_audit),
        full_seed_sha256=sha(full_seed), projective_census=census, candidates=len(records), anchors=len(anchors),
        verifier_sha256=sha(Path(__file__)), artifacts=portable,
        canonicality='Audited executable identity; every explicit equivalence basis independently replayed',
        footprint='Every physical flag preserved; exact unit-check lower bound and literal schedule replayed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('raw', 'spec', 'full-seed', 'campaign', 'group', 'tensor', 'ancestry-audit', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--expected-spec-sha256', required=True)
    parser.add_argument('--expected-ancestry-sha256', required=True)
    args = vars(parser.parse_args())
    output = args.pop('output')
    require(not output.exists(), 'Refusing to overwrite an independent verification certificate')
    result = verify(**args)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'artifacts'}))


if __name__ == '__main__':
    main()
