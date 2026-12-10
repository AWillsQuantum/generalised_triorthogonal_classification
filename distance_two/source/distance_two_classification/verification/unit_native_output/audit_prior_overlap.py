"""Independent exact lookup of retained bounded IDs in the final q11 key array.

This checks arithmetic only, not physical or classification completeness.
No producer modules are imported; the sorted-array authority is externally pinned.
"""
import argparse
import hashlib
import json
import mmap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GROUP_PIN = '691d1f98a5fde102368a4448186cf4ee18dfe1b4a97c2b0785fb520f95d895a0'
PRIOR_PIN = '29fd8d040e94b279d513cec886041dc5ecbf4fc55c18b19074de58175350db44'


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists(), 'Preserve existing arithmetic audits'
    gp = ROOT / 'results/unit30-q11-complete-normalization/groups/groups.json'
    pp = Path(__file__).parent / 'prior_registry/retained/manifest.json'
    assert digest(gp) == GROUP_PIN and digest(pp) == PRIOR_PIN
    groups, prior = json.loads(gp.read_bytes()), json.loads(pp.read_bytes())
    binary = gp.parent / groups['bounded_records']['path']
    assert groups['bounded_records']['bytes_per_record'] == 40
    assert digest(binary) == groups['bounded_records']['sha256']
    total = groups['bounded_classes']
    assert binary.stat().st_size == total * 40
    rows_path = pp.parent / 'prior.jsonl'
    assert digest(rows_path) == prior['prior_jsonl_sha256']
    old_ids, keys, old_fallback = set(), set(), set()
    with rows_path.open() as handle:
        for line in handle:
            row = json.loads(line)
            assert row['output_id'] not in old_ids
            old_ids.add(row['output_id'])
            tag = row['normalization_tag']
            if tag.startswith('bounded-'):
                key = bytes.fromhex(tag[len('bounded-'):])
                assert len(key) == 32 and key not in keys
                keys.add(key)
            else:
                assert tag == 'fallback-' + row['output_id']
                old_fallback.add(row['output_id'])
    assert len(old_ids) == prior['classes'] == 44707
    present, absent = [], []
    with binary.open('rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as array:
        for key in sorted(keys):
            low, high = 0, total
            while low < high:
                mid = (low + high) // 2
                if array[40*mid:40*mid+32] < key:
                    low = mid + 1
                else:
                    high = mid
            found = low < total and array[40*low:40*low+32] == key
            (present if found else absent).append(key.hex())
    result = dict(
        schema='d2-unit11-prior-overlap-arithmetic-audit-v1', status='PASS',
        scope='Exact prior-key lookup in an already certified sorted grouping array; no new completeness claim.',
        source_sha256=digest(Path(__file__)), groups_sha256=GROUP_PIN,
        prior_manifest_sha256=PRIOR_PIN, prior_jsonl_sha256=digest(rows_path),
        bounded_binary_sha256=digest(binary), bounded_classes=total,
        retained_prior_classes=len(old_ids), prior_bounded=len(keys),
        prior_fallback=len(old_fallback), prior_bounded_reobserved=len(present),
        prior_bounded_absent=len(absent), absent_bounded_keys=absent,
        new_bounded_classes=total-len(present),
        sector_classes_before_new_fallback=len(old_ids)+total-len(present))
    assert (len(keys), len(old_fallback), len(present), len(absent)) == (44664, 43, 44526, 138)
    assert result['new_bounded_classes'] == 52676756
    assert result['sector_classes_before_new_fallback'] == 52721463
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps({key: result[key] for key in ('status', 'prior_bounded_reobserved', 'prior_bounded_absent', 'new_bounded_classes', 'sector_classes_before_new_fallback')}))


if __name__ == '__main__':
    main()
