"""Prepare an exact, explicitly scoped unit28/k13 receipt and identity registry.

Existing legacy names are retained.  Missing names use a finite-sector namespace
which is admissible only through input29. A later revision adds legacy aliases
without changing any previously selected primary ID.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
NORMAL = D2 / 'verification/intrinsic_normalization'
sys.path.insert(0, str(NORMAL))
from audit_pair30 import combine, solve
from independent_audit import image, rank
from independent_physical import physical_words
sys.path.insert(0, str(D2.parent / 'research/verification'))
from width import schedule
spec = importlib.util.spec_from_file_location('independent_physical_replay', D2 / 'baseline/projective_processing/verify.py')
REPLAY = importlib.util.module_from_spec(spec)
spec.loader.exec_module(REPLAY)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def words_from_id(name):
    value = name.split('_', 1)[1]
    assert len(value) % 16 == 0
    return [int(value[i:i + 16], 16) for i in range(0, len(value), 16)]


def legacy_name(dimension, value):
    scheme = 'lexicographic' if dimension <= 6 else 'pairing-product-graph-v1' if dimension <= 11 else 'line-product-graph-v2'
    assert value['canonicalization'] == scheme and value['intrinsic_k'] == dimension
    return ('Q' if dimension <= 6 else 'GQ') + str(dimension) + '_' + ''.join(f'{w:016x}' for w in value['output_words'])


def sources():
    files = [Path(__file__), HERE / 'import_legacy.py', NORMAL / 'audit_pair30.py',
             NORMAL / 'independent_audit.py', NORMAL / 'independent_physical.py',
             D2 / 'baseline/projective_processing/verify.py', D2.parent / 'research/verification/width.py']
    return {str(path.resolve().relative_to(D2.parent)): sha(path) for path in files}


def prepare(output, prior_path=None):
    if output.exists():
        raise ValueError('Use a fresh immutable identity/receipt destination')
    domain_path = D2 / 'baseline/tasks27-28.json'
    domain = read(domain_path)
    unit = (1 << 28) - 1
    task = next(t for t in domain['tasks'] if (t['n'], t['r'], t['k']) == (28, 1, 13))
    assert task['check_rows'] == [unit] and domain['maximum_length'] == 28
    sector_path = D2 / 'results/sector-q13-through29.json'
    sector = read(sector_path)
    audit_path = NORMAL / 'independent-sectors-final.json'
    audit = read(audit_path)
    assert audit['status'] == 'PASS' and next(x for x in audit['sectors'] if x['intrinsic_dimension'] == 13)['sector_sha256'] == sha(sector_path)
    assert sector['sector_complete'] and sector['classified_output_classes'] == 135
    for name, digest in sector['evidence'].items():
        assert sha(D2 / name) == digest
    raw_path = D2 / 'verification/selfdual-seeds/n28/q13-raw.jsonl'
    proof_path = raw_path.with_name('q13-ledger.proof.json')
    proof = read(proof_path)
    raw = [json.loads(line) for line in raw_path.open()]; census = raw.pop()
    assert census == proof['census'] and census['kind'] == 'census' and census['mode'] == 'orbits'
    assert len(raw) == 158 == census['nonzero_representatives']
    corpus_path = next(D2 / p for p in sector['evidence'] if p.endswith('/corpus.json'))
    corpus = read(corpus_path)
    inputs = [json.loads(line) for line in (corpus_path.parent / 'inputs.jsonl').open()]
    assert corpus['raw_sha256'] == sha(raw_path) and corpus['inputs_sha256'] == sha(corpus_path.parent / 'inputs.jsonl')
    answers = {}
    for name in sector['evidence']:
        if '/part-' in name and name.endswith('.jsonl'):
            for line in (D2 / name).open():
                i, value = json.loads(line)
                assert i not in answers
                answers[i] = value
    assert set(answers) == set(range(len(raw)))
    direct = D2 / 'results/engaging/descent-773e90f614396ee6-protocol-n28/direct-q13'
    direct_inputs = read(direct / 'inputs.json')
    assert direct_inputs['raw_sha256'] == sha(raw_path) and direct_inputs['task'] == task
    assert direct_inputs['domain_sha256'] == sha(domain_path)
    build_path = D2 / 'baseline/length30_31/build-engaging/tensor-worker-length31.build.json'
    assert direct_inputs['build_sha256'] == sha(build_path)
    assert direct_inputs['tensor_sha256'] == read(build_path)['binary_sha256']
    anchors = {}; anchor_files = {}
    for path in sorted(direct.glob('[0-9]*.json')):
        index = int(path.stem); value = read(path)
        assert 0 <= index < len(raw)
        legacy_name(raw[index]['intrinsic_k'], value)
        REPLAY.replay_basis(raw[index], value['witness']['basis_in_logical_rows'], raw[index]['intrinsic_k'], value['output_words'])
        anchors[index] = value; anchor_files[str(path.relative_to(D2))] = sha(path)
    prior = None if prior_path is None else read(prior_path)
    if prior is not None:
        assert prior['schema'] == 'd2-unit-high-identity-v1' and prior['sector_sha256'] == sha(sector_path)
        assert prior['maximum_input_length'] == 29 and prior['intrinsic_dimension'] == 13
    class_map = {}; membership = {}; target_basis = {}
    for row in sector['frontier']:
        label = row['local_output_label']; indices = [v['index'] for v in row['physical_representatives']]
        available = [i for i in indices if i in anchors]
        aliases = {legacy_name(13, anchors[i]):dict(words=anchors[i]['output_words'], witnesses=[j for j in available if legacy_name(13, anchors[j]) == legacy_name(13, anchors[i])]) for i in available}
        assert len(aliases) <= 1, 'Equivalent tensors acquired different original canonical IDs'
        if prior is not None:
            old = prior['classes'][label]
            assert old['physical_indices'] == indices
            assert set(old['legacy_aliases']) <= set(aliases)
            primary = {field:old[field] for field in ('output_id','canonicalization','output_words')}
        elif available:
            value = anchors[available[0]]
            primary = dict(output_id=legacy_name(13, value), canonicalization=value['canonicalization'], output_words=value['output_words'])
        elif label.startswith('bounded-'):
            primary = dict(output_id='FQ13L29-' + label, canonicalization='finite-sector-bounded-v1', output_words=answers[indices[0]]['words'])
        else:
            assert label.startswith('singleton-') and len(indices) == 1
            primary = dict(output_id='FQ13L29-' + label, canonicalization='finite-sector-singleton-v1', output_words=inputs[indices[0]]['words'])
        class_map[label] = dict(primary, physical_indices=indices, legacy_aliases=aliases)
        for index in indices:
            membership[index] = label
            if primary['canonicalization'] == 'finite-sector-bounded-v1':
                basis = answers[index]['basis']
            elif primary['canonicalization'] == 'finite-sector-singleton-v1':
                basis = [1 << j for j in range(13)]
            else:
                assert available
                anchor_index = next(i for i in available if anchors[i]['output_words'] == primary['output_words'])
                old_basis = anchors[anchor_index]['witness']['basis_in_logical_rows']
                if index == anchor_index:
                    basis = old_basis
                else:
                    assert answers[index]['bounded'] and answers[anchor_index]['bounded']
                    basis = [combine(answers[index]['basis'], solve(answers[anchor_index]['basis'], v)) for v in old_basis]
            REPLAY.replay_basis(raw[index], basis, 13, primary['output_words'])
            target_basis[index] = basis
    assert len(class_map) == 135 and len(membership) == 148
    if prior is not None:
        assert set(class_map) == set(prior['classes'])
    registry_path = NORMAL / 'through27-translation.json'
    registry = read(registry_path)
    legacy_lookup = {(record['q'],tuple(record['words'])):(name,record) for name,record in registry['classes'].items() if record['branch']=='bounded'}
    lower = {}
    for index, row in enumerate(raw):
        if row['intrinsic_k'] == 13:
            continue
        dimension = row['intrinsic_k']; normalized = answers[index]
        assert normalized['bounded']
        name, record = legacy_lookup[(dimension, tuple(normalized['words']))]
        words = words_from_id(name)
        intrinsic_basis = [combine(normalized['basis'], solve(record['legacy_basis'], 1 << j)) for j in range(dimension)]
        coordinates = [solve(row['logical_rows'], value) for value in inputs[index]['intrinsic_physical_rows']]
        physical_basis = [combine(coordinates, v) for v in intrinsic_basis]
        REPLAY.replay_basis(row, physical_basis, dimension, words)
        if index in anchors:
            assert legacy_name(dimension, anchors[index]) == name
        lower[str(index)] = dict(output_id=name, output_words=words,
            canonicalization='pairing-product-graph-v1' if dimension <= 11 else 'line-product-graph-v2')
        target_basis[index] = physical_basis
    assert len(lower) == 10
    manifest = dict(schema='d2-unit-high-identity-v1', intrinsic_dimension=13, maximum_input_length=29,
        task=task, domain_sha256=sha(domain_path), sector_sha256=sha(sector_path),
        independent_sector_audit_sha256=sha(audit_path), lower_legacy_registry_sha256=sha(registry_path),
        raw_sha256=sha(raw_path), ledger_proof_sha256=sha(proof_path),
        direct_inputs_sha256=sha(direct / 'inputs.json'), direct_build_sha256=sha(build_path),
        legacy_witness_files=anchor_files, classes=class_map, lower_intrinsic=lower,
        parent_identity_sha256=None if prior_path is None else sha(prior_path), sources=sources(),
        scope='Only input lengths<=29. Intrinsic13 occurs only in unit28/k13; no generic merger may assume these finite-sector IDs are universal canonical keys.',
        revision_rule='Primary IDs are immutable. Later direct legacy IDs become explicit aliases; they never rename an issued class.')
    output.mkdir(parents=True)
    manifest_path = output / 'identity.json'; manifest_path.write_bytes(packed(manifest))
    candidates = []
    for index, row in enumerate(raw):
        name = class_map[membership[index]] if index in membership else lower[str(index)]
        matrix = [format(v, '028b')[::-1] for v in row['logical_rows'] + row['check_rows']]
        timing = schedule(matrix, 13, list(range(1,29)))
        candidate = dict(row, kind='candidate', **{field:name[field] for field in ('output_id','output_words','canonicalization')},
                         generator_matrix_rows=matrix, N=14, w=14, schedule=timing)
        REPLAY.replay_schedule(row, candidate)
        candidates.append(candidate)
    receipt = dict(schema='d2-unit-high-task-v1', inputs=dict(task=task,domain_sha256=sha(domain_path),mode='orbits',
        worker_sha256=proof['worker_sha256'],execution=dict(kind='unit-high-finite-sector-v1',identity_sha256=sha(manifest_path))),
        census=census,candidates=candidates,worker_stdout_sha256=sha(raw_path),identity_sha256=sha(manifest_path),
        maximum_identity_scope_length=29,basis_witnesses={str(i):target_basis[i] for i in range(len(raw))})
    receipt_path = output / f'unit-high-task-{task["index"]:06d}.json'; receipt_path.write_bytes(packed(receipt))
    result = dict(status='PASS',manifest_sha256=sha(manifest_path),receipt_sha256=sha(receipt_path),
        physical_candidates=len(raw),intrinsic13_classes=len(class_map),legacy_intrinsic13_classes=sum(v['output_id'].startswith('GQ') for v in class_map.values()),
        finite_sector_classes=sum(v['output_id'].startswith('FQ') for v in class_map.values()),lower_intrinsic_candidates=len(lower))
    (output/'preparation.json').write_bytes(packed(result));print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path);parser.add_argument('--prior-manifest',type=Path)
    args=parser.parse_args();prepare(args.output,args.prior_manifest)


if __name__=='__main__':main()
