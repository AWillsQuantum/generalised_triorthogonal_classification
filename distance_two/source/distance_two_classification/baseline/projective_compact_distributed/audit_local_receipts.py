"""Verify local retention of every original receipt used by the 7529-range census.

This checks receipt retention and existing certificate links, not the original
large native payloads or the final child union; those have separate audits.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN = 'ee7cf262351bef5204209bdffac5341b44bde6e6fcf5fed364eb7a1792b22868'
INDEX = '0b4677592adb47e7b81d890882e50bd43acee2337f06b7a74afff7dae92a6e2a'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def main():
    plan_path = ROOT / 'baseline/projective_compact_distributed/production-plan.json'
    index_path = ROOT / 'baseline/projective_compressed/q11-parent-index.json'
    assert sha(plan_path) == PLAN and sha(index_path) == INDEX
    plan, index = read(plan_path), read(index_path)
    authority_path = ROOT / 'baseline/projective_compact_distributed/pm-original-replay-authority.json'
    assert sha(authority_path) == '427f1b5d09d163d1fb27bf0e52f03af8609a53b318a0bf313a43ef2636ae908c'
    pm_authority = {v['range_id']: v for v in read(authority_path)['rows']}
    replicas = {}
    for folder in (ROOT / 'results/engaging').glob('projective-pm-replay-*'):
        for p in folder.rglob('*.receipt.json'):
            replicas[sha(p)] = p
    leaves = ROOT / 'results/engaging/compact-leaves-ee7cf262351bef52'
    records, certificates = {}, []
    for group in plan['groups']:
        gid = group['group_id']
        candidates = sorted(leaves.glob(f'group-{gid:04d}-complete-*.json'))
        assert candidates, ('missing group', gid)
        receipt = candidates[0]
        done = read(receipt)
        assert done['status'] == 'PASS' and done['plan_sha256'] == PLAN
        assert done['group_id'] == gid and done['range_ids'] == group['range_ids']
        source = leaves / done['source_certificate']
        assert sha(source) == done['source_certificate_sha256']
        cert = read(source)
        assert cert['status'] == 'PASS' and cert['range_ids'] == group['range_ids']
        assert cert['index_sha256'] == INDEX
        manifest = leaves / done['leaf'] / 'manifest.json'
        assert sha(manifest) == done['manifest_sha256'] == cert['leaf_sha256']
        assert sorted(p['range_id'] for p in cert['parts']) == group['range_ids']
        folder = ROOT / 'results' / group['site'] / group['campaign'] / 'q11-parts-zstd'
        for part in cert['parts']:
            rid = part['range_id']
            assert rid not in records
            expected = index['ranges'][rid]
            native_path = folder / f"{expected['start']:09d}-{expected['count']:05d}.jsonl.receipt.json"
            original = read(native_path)
            if group['site'] == 'perlmutter':
                original_pin = pm_authority[rid]['receipt_sha256']
                assert sha(native_path) == original_pin
                assert original == pm_authority[rid]['receipt']
                source_path = replicas[part['receipt_sha256']]
                native = read(source_path)
                assert native['native'] == original['native'] and native['footer'] == original['footer']
                assert native['storage']['compressed_sha256'] == original['storage']['compressed_sha256']
            else:
                source_path = native_path
                native = original
            assert sha(source_path) == part['receipt_sha256'], source_path
            assert native['schema'] == 'd2-projective-native-zstd-v1'
            assert native['native']['output_sha256'] == part['native_sha256']
            assert native['storage']['compressed_sha256'] == part['compressed_sha256']
            inp = native['native']['inputs']
            assert (inp['start'], inp['count'], inp['payload_sha256']) == (
                expected['start'], expected['count'], expected['payload_sha256'])
            assert inp['domain']['n'] == 30 and inp['domain']['k'] == 11
            foot = native['footer']
            assert foot['input_projective_orbits'] == expected['count']
            assert foot['admissible_functionals'] == expected['admissible_functionals']
            assert foot['weighted_incidence'] == expected['weighted_incidence']
            assert foot['distinct_projective_orbits'] == part['occurrences']
            records[rid] = dict(path=str(native_path.relative_to(ROOT)), sha256=sha(native_path),
                                parents=expected['count'], native_sha256=part['native_sha256'],
                                used_receipt=str(source_path.relative_to(ROOT)), used_receipt_sha256=sha(source_path))
        certificates.append(dict(group_id=gid, complete=str(receipt.relative_to(ROOT)),
                                 complete_sha256=sha(receipt), source=str(source.relative_to(ROOT)),
                                 source_sha256=sha(source)))
    assert sorted(records) == list(range(7529)) == list(range(len(index['ranges'])))
    result = dict(schema='d2-local-original-native-receipts-v1', status='PASS', n=30, k=11,
                  range_count=len(records), parent_count=sum(x['parents'] for x in records.values()),
                  plan_sha256=PLAN, index_sha256=INDEX, verifier_sha256=sha(Path(__file__)),
                  pm_original_authority_sha256=sha(authority_path),
                  receipts=records, certificates=certificates,
                  scope='All original Engaging/Perlmutter receipt bytes retained locally and matched to independently replayed leaf certificates. Large native payloads remain in their original campaigns; final complete child union and ancestry are separately required.')
    out = ROOT / 'cluster/q11-original-receipts-local-audit.json'
    body = (json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if out.exists():
        assert out.read_bytes() == body
    else:
        temporary = out.with_suffix('.writing')
        temporary.write_bytes(body)
        temporary.rename(out)
    print(json.dumps(dict(status='PASS', ranges=len(records), parents=result['parent_count'],
                          output=str(out), sha256=sha(out))))

if __name__ == '__main__':
    main()
