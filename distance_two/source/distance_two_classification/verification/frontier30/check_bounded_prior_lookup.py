"""Independently count earlier q11 keys present in the full sorted binary index."""
import hashlib
import json
import mmap
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GROUPS = ROOT / 'results/unit30-q11-complete-normalization/groups/groups.json'
PRIOR = ROOT / 'verification/unit_native_output/prior_registry/retained/prior.jsonl'
GROUP_PIN = '691d1f98a5fde102368a4448186cf4ee18dfe1b4a97c2b0785fb520f95d895a0'
PRIOR_PIN = '7386e8423d9e1f95f3dea797b500f0f0fdc1bca4125374511a2e03cd4a4ea454'


def contains_key(index, count, key):
    low, high = 0, count
    while low < high:
        mid = (low + high) // 2
        offset = 40 * mid
        if index[offset:offset + 32] < key:
            low = mid + 1
        else:
            high = mid
    offset = 40 * low
    return low < count and index[offset:offset + 32] == key


def main():
    groups_data = GROUPS.read_bytes()
    prior_data = PRIOR.read_bytes()
    if hashlib.sha256(groups_data).hexdigest() != GROUP_PIN or hashlib.sha256(prior_data).hexdigest() != PRIOR_PIN:
        raise ValueError('Full grouping or earlier registry differs from its authority')
    groups = json.loads(groups_data)
    record = groups['bounded_records']
    path = GROUPS.parent / record['path']
    count = groups['bounded_classes']
    tags = [json.loads(line)['normalization_tag'] for line in prior_data.splitlines()]
    if len(set(tags)) != len(tags) or path.stat().st_size != 40 * count:
        raise ValueError('Repeated earlier output key or wrong index size')
    bounded = [bytes.fromhex(tag.removeprefix('bounded-')) for tag in tags if tag.startswith('bounded-')]
    if any(len(key) != 32 for key in bounded):
        raise ValueError('Unexpected tensor key length')
    with path.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != record['sha256']:
            raise ValueError('Full bounded index differs from grouping receipt')
        with mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as index:
            observed = sum(contains_key(index, count, key) for key in bounded)
    print(json.dumps(dict(groups_sha256=GROUP_PIN, bounded_index_sha256=record['sha256'],
                          prior_registry_sha256=PRIOR_PIN, prior=len(tags), prior_bounded=len(bounded),
                          prior_bounded_reobserved=observed, prior_bounded_absent=len(bounded) - observed,
                          bounded_classes=count, new_bounded=count - observed,
                          sector_before_new_exceptional_classes=len(tags) + count - observed), indent=2))


if __name__ == '__main__':
    main()
