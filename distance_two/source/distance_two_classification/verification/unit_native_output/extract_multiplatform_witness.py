"""Reconstruct and independently replay selected bounded q11 class witnesses.

Class indices refer to the sorted, exact 40-byte class stream in the pinned
grouping receipt. Physical ordinals retain the pinned corpus identity, even
when that corpus is an incomplete cohort.
"""
import argparse, hashlib, json, os, pathlib, struct, tempfile
import codec

H = pathlib.Path(__file__).resolve().parent

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('groups', 'plan', 'campaigns', 'input', 'output'):
        p.add_argument('--' + name, type=pathlib.Path, required=True)
    for name in ('groups', 'plan'):
        p.add_argument('--' + name + '-sha256', required=True)
    p.add_argument('--class-index', action='append', type=int, required=True)
    a = p.parse_args()
    need(not a.output.exists(), 'Fresh witness output required')
    need(sha(a.groups) == a.groups_sha256 and sha(a.plan) == a.plan_sha256,
         'Caller-pinned grouping or normalization plan changed')
    g, plan = (json.loads(path.read_bytes()) for path in (a.groups, a.plan))
    need(g['schema'] == 'd2-unit-native-multiplatform-output-groups-v1'
         and g['complete_for_normalization_domain']
         and plan['schema'] == 'd2-unit-native-normalization-plan-v1'
         and (g['n'], g['k'], plan['n'], plan['k']) == (30, 11, 30, 11)
         and g['records'] == plan['records']
         and g['authority']['plan_sha256'] == a.plan_sha256
         and g['complete_physical_domain'] == plan['complete_physical_domain']
         and g['physical_ordinal_scope'] == dict(input_sha256=plan['input_sha256'],
                 producer_proof_sha256=plan['producer_proof_sha256']),
         'Wrong normalization or physical ordinal scope')
    need(sha(a.campaigns) == g['authority']['normalization_campaigns_sha256'],
         'Normalization platform authority changed')
    campaigns = json.loads(a.campaigns.read_bytes())
    need(campaigns['schema'] == 'd2-unit-native-disjoint-platform-campaigns-v1'
         and campaigns['plan_sha256'] == a.plan_sha256, 'Wrong platform authority scope')
    locations = {}
    for entry in campaigns['campaigns']:
        identity = entry['identity_sha256']
        location = a.campaigns.parent / entry['directory']
        need(identity not in locations and sha(location / 'identity.json') == identity,
             'Repeated or changed platform identity')
        locations[identity] = location
    need(sorted(locations) == g['authority']['normalization_identities_sha256'],
         'Incomplete platform identity set')
    need(a.input.stat().st_size == 44 * plan['records'] and sha(a.input) == plan['input_sha256'],
         'Physical source bytes changed')
    bounded = a.groups.parent / g['bounded_records']['path']
    need(bounded.stat().st_size == 40 * g['bounded_classes']
         and sha(bounded) == g['bounded_records']['sha256'], 'Class stream changed')
    selected = sorted(set(a.class_index))
    need(len(selected) == len(a.class_index) and len(selected) <= 1024
         and all(0 <= i < g['bounded_classes'] for i in selected), 'Invalid bounded class indices')
    end = 0
    for r in plan['ranges']:
        need(r['first'] == end and 0 < r['count'] <= 65536, 'Invalid physical range partition')
        end += r['count']
    need(end == plan['records'], 'Incomplete physical range partition')
    pins = {x['range_id']: x['normalization_receipt_sha256'] for x in g['range_receipts']}
    platform_ids = {x['range_id']: x['normalization_identity_sha256'] for x in g['range_receipts']}
    need(all(identity in locations for identity in platform_ids.values()), 'Unknown range execution identity')
    need(len(pins) == len(plan['ranges']) and sorted(pins) == list(range(len(plan['ranges']))),
         'Incomplete normalization receipt bindings')
    chosen = []
    with bounded.open('rb') as f:
        for class_index in selected:
            f.seek(40 * class_index)
            words = struct.unpack('>5Q', f.read(40))
            chosen.append((class_index, words[:4], words[4]))
    by_range = {}
    for class_index, words, ordinal in chosen:
        need(ordinal < plan['records'], 'Physical representative outside corpus')
        rid = next(i for i, r in enumerate(plan['ranges'])
                   if r['first'] <= ordinal < r['first'] + r['count'])
        by_range.setdefault(rid, {})[ordinal] = (class_index, words)
    results = {}
    with a.input.open('rb') as physical:
        for rid, indices in by_range.items():
            r = plan['ranges'][rid]
            identity_sha = platform_ids[rid]
            rp = locations[identity_sha] / 'chunks' / f'{rid:09}.json'
            bp = rp.with_suffix('.bin')
            need(sha(rp) == pins[rid], 'Original normalization receipt changed')
            receipt = json.loads(rp.read_bytes())
            need(receipt['schema'] == 'd2-unit-native-normalization-range-v1'
                 and receipt['inputs'] == dict(identity_sha256=identity_sha, range_id=rid, range=r)
                 and receipt['data_sha256'] == sha(bp)
                 and receipt['independent_replay']['status'] == 'PASS',
                 'Normalization interval source changed')
            for record in codec.read(bp, (30, 11, r['first'], r['count'])):
                ordinal = record['index']
                if ordinal not in indices:
                    continue
                class_index, words = indices[ordinal]
                need(record['status'] == 1 and tuple(record['words']) == words,
                     'Class representative does not have its published exact key')
                physical.seek(44 * ordinal)
                rows = list(struct.unpack('>11I', physical.read(44)))
                codec.replay(30, 11, rows, record)
                full = [(1 << 30) - 1] + rows
                columns = [sum(((row >> j) & 1) << i for i, row in enumerate(full))
                           for j in range(30)]
                widths = [codec.rank(columns[:j + 1]) for j in range(30)]
                need(max(widths) == 12 and widths[-1] == 12, 'Literal unit schedule width failed')
                results[class_index] = dict(class_index=class_index,
                    normalization_tag='bounded-' + struct.pack('>4Q', *words).hex(),
                    physical_index=ordinal, physical_input_sha256=plan['input_sha256'],
                    physical_proof_sha256=plan['producer_proof_sha256'],
                    n=30, r=1, k=11, intrinsic_k=11, d_Z=2, N=12, w=12,
                    distance_two_coefficient=435, check_rows=[(1 << 30) - 1],
                    logical_rows=rows, intrinsic_basis=record['basis'],
                    output_words=list(words), canonical_logical_rows=codec.transform(rows, record['basis']),
                    column_order=list(range(1, 31)), inclusive_cut_widths=widths,
                    normalization_range_id=rid, normalization_identity_sha256=identity_sha, normalization_receipt_sha256=pins[rid],
                    normalization_data_sha256=receipt['data_sha256'])
    need(len(results) == len(selected), 'Missing selected witness')
    result = dict(schema='d2-unit11-multiplatform-explicit-witness-extraction-v1', status='PASS',
        complete_physical_domain=g['complete_physical_domain'],
        scope='Positive explicitly reconstructed witnesses only; class completeness and prior aliases remain in the separately pinned sector certificates.',
        groups_sha256=a.groups_sha256, plan_sha256=a.plan_sha256,
        sources={name:sha(H / name) for name in ('extract_multiplatform_witness.py', 'codec.py')},
        records=[results[i] for i in selected])
    a.output.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=a.output.parent, prefix='.' + a.output.name, delete=False) as f:
            temp = pathlib.Path(f.name)
            f.write((json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode())
        os.link(temp, a.output)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    print(json.dumps(dict(status='PASS', witnesses=len(results), output_sha256=sha(a.output))))

if __name__ == '__main__':
    main()
