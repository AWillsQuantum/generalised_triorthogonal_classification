"""Independent adversarial evidence tests; never modifies producer artifacts."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
SPEC = importlib.util.spec_from_file_location('projective_verify', D2 / 'baseline/projective_processing/verify.py')
VERIFY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VERIFY)


def run():
    base = dict(raw=D2 / 'baseline/projective_descent/validation/n16',
        spec=D2 / 'verification/selfdual-grouped-n16/task.json',
        full_seed=D2 / 'verification/selfdual-grouped-n16/level/q07-ledger.jsonl',
        campaign=D2 / 'baseline/projective_processing/validation/n16',
        group=D2 / 'baseline/grouped_levels/build/group-worker',
        tensor=D2 / 'baseline/length30_31/build-local/tensor-worker-length31',
        ancestry_audit=HERE / 'projective-chain16-q6-audit.json')
    base['expected_spec_sha256'] = VERIFY.sha(base['spec'])
    base['expected_ancestry_sha256'] = VERIFY.sha(base['ancestry_audit'])
    good = VERIFY.verify(**base)
    cases = []
    def write(path, value):
        path.write_text(json.dumps(value) + '\n')
    def check(name, mutate):
        with tempfile.TemporaryDirectory(prefix='projective-test-', dir=HERE) as temporary:
            root = Path(temporary)
            args = dict(base)
            for key in ('raw', 'campaign'):
                args[key] = root / key
                shutil.copytree(base[key], args[key])
            for key in ('spec', 'ancestry_audit'):
                args[key] = root / (key + '.json')
                shutil.copyfile(base[key], args[key])
            result = args['campaign'] / 'task-000000-orbits.json'
            groups = args['campaign'] / 'grouped-unit-q06/groups.json'
            anchors = args['campaign'] / 'grouped-unit-q06/anchors-000.jsonl'
            mutate(args, result, groups, anchors)
            try:
                VERIFY.verify(**args)
            except (ValueError, KeyError, TypeError, IndexError):
                cases.append(dict(case=name, rejected=True))
            else:
                raise AssertionError('Accepted hostile evidence: ' + name)
    def result_mutation(field, value):
        def mutate(args, result, groups, anchors):
            document = VERIFY.read(result)
            document['candidates'][0][field] = value
            write(result, document)
        return mutate
    check('changed_physical_width', result_mutation('w', 6))
    check('changed_legacy_output_id', result_mutation('output_id', 'Q1_0000000000000001'))
    def census(args, result, groups, anchors):
        doc = VERIFY.read(result); doc['census']['weighted_subspaces'] = 123
        write(result, doc)
    check('fabricated_all_isotropic_census', census)
    def spec(args, result, groups, anchors):
        doc = VERIFY.read(args['spec']); doc['task']['index'] = 1; write(args['spec'], doc)
    check('changed_spec_against_trusted_pin', spec)
    def audit(args, result, groups, anchors):
        doc = VERIFY.read(args['ancestry_audit']); doc['levels'][-1]['projective_mass'] += 1
        write(args['ancestry_audit'], doc)
    check('changed_audit_against_trusted_pin', audit)
    def basis(args, result, groups, anchors):
        doc = VERIFY.read(groups); doc['members'][0][1][0] = 0; write(groups, doc)
        final = VERIFY.read(result); final['descent_evidence']['groups_sha256'] = VERIFY.sha(groups); write(result, final)
    check('group_basis_tamper_with_rebound_container_hash', basis)
    def anchor(args, result, groups, anchors):
        records = VERIFY.lines(anchors); records[0][1]['witness']['basis_in_logical_rows'][0] = 0
        anchors.write_text(''.join(json.dumps(x) + '\n' for x in records))
        final = VERIFY.read(result); final['descent_evidence']['parts'][anchors.name] = VERIFY.sha(anchors); write(result, final)
    check('canonical_basis_tamper_with_rebound_container_hash', anchor)
    def scheme(args, result, groups, anchors):
        records = VERIFY.lines(anchors); records[0][1]['canonicalization'] = 'line-product-graph-v2'
        anchors.write_text(''.join(json.dumps(x) + '\n' for x in records))
        final = VERIFY.read(result); final['descent_evidence']['parts'][anchors.name] = VERIFY.sha(anchors); write(result, final)
    check('mixed_canonical_scheme', scheme)
    def raw(args, result, groups, anchors):
        path = args['raw'] / 'q06-raw.jsonl'; entries = VERIFY.lines(path); entries.pop(0)
        path.write_text(''.join(json.dumps(x) + '\n' for x in entries))
    check('missing_physical_candidate', raw)
    def ancestor(args, result, groups, anchors):
        path = args['raw'] / 'q07-ledger.proof.json'; doc = VERIFY.read(path)
        doc['parts'] = doc['parts'][:-1]; write(path, doc)
    check('missing_ancestor_chunk', ancestor)
    def source(args, result, groups, anchors):
        path = args['campaign'] / 'grouped-unit-q06/inputs.json'; doc = VERIFY.read(path)
        doc['projective_claim']['adapter_sources'].pop('distance_two_classification/baseline/run.py')
        write(path, doc)
    check('incomplete_source_closure', source)
    output = dict(status='PASS', verifier_sha256=VERIFY.sha(Path(VERIFY.__file__)),
        test_sha256=VERIFY.sha(Path(__file__)), valid_result_sha256=good['result_sha256'], cases=cases)
    destination = HERE / 'projective-processing-fault-audit.json'
    if destination.exists():
        raise ValueError('Refusing to overwrite audit')
    write(destination, output)
    print(json.dumps(output))


if __name__ == '__main__':
    run()
