"""Prepare all length-28 parents or compare their complete restriction output to the child census."""
from array import array
from pathlib import Path
import argparse
import json
import struct
import sys

from check_arrays import HERE, LAYOUT, header, sha

D2 = HERE.parents[1]


def read(path):
    return json.loads(path.read_bytes())


def catalog_control():
    audit = D2/'results/alternating10-physical28/audit.json'
    catalog = HERE/'source/hashes.npy'
    indices = audit.parent/'observed-dimension10-catalog-indices-u32le.bin'
    previous = read(audit)
    assert sha(indices) == previous['intrinsic10_catalog_indices_sha256']
    assert sha(catalog) == previous['original_hashes_sha256']
    offset = header(catalog, LAYOUT['hashes'])
    with catalog.open('rb') as stream:
        stream.seek(offset)
        keys = array('Q')
        keys.fromfile(stream, LAYOUT['hashes'][1][0])
    lookup = {keys[i]: i for (i,) in struct.iter_unpack('<I', indices.read_bytes())}
    assert len(lookup) == previous['distinct_invariants_by_intrinsic']['10']
    return lookup, audit


def prepare(root):
    reference = D2/'staging/unit-mid-input-2d91eda77bdcf283/manifest.json'
    level = read(reference)['levels']['11']
    raw = D2/level['raw_path']
    proof = D2/level['proof_path']
    assert sha(raw) == level['raw_sha256'] and sha(proof) == level['proof_sha256']
    root.mkdir()
    parents = root/'parents-u32be.bin'
    count = 0
    footer = None
    with parents.open('wb') as output, raw.open('rb') as source:
        for line in source:
            item = json.loads(line)
            assert footer is None
            if item['kind'] == 'projective_census':
                footer = item
                continue
            assert item['kind'] == 'raw_candidate' and item['n'] == 28 and item['k'] == 11
            assert item['d_Z'] == 2 and item['check_rows'] == [(1<<28)-1]
            output.write(struct.pack('>11I', *item['logical_rows']))
            count += 1
    assert footer == level['census'] and count == footer['nonzero_representatives'] == footer['projective_representatives']
    sample = dict(status='PASS', n=28, parents=count, parents_sha256=sha(parents),
                  scope='All length-28 projective unit-check flags with eleven logical rows.',
                  logical_source_sha256=sha(raw), ancestry_proof_sha256=sha(proof), reference_sha256=sha(reference))
    (root/'sample.json').write_text(json.dumps(sample,indent=2)+'\n')
    lookup, audit = catalog_control()
    # Shards record every observed hash. A single known target also exercises witness emission.
    key = min(lookup)
    target = root/'targets.bin'
    target.write_bytes(struct.pack('<QI', key, lookup[key]))
    (root/'manifest.json').write_text(json.dumps(dict(targets_sha256=sha(target),bounds_sha256=sha(audit)),indent=2)+'\n')
    print(count,len(lookup),flush=True)


def finish(root, paths):
    parents = read(root/'sample.json')
    lookup, audit = catalog_control()
    entries = sorted([(read(p/'search.json')['first_parent'], p) for p in paths])
    observed = set()
    ranges = []
    totals = {k: 0 for k in ('hyperplanes','projective_hyperplanes','selected_projective_hyperplanes','intrinsic10_hyperplanes')}
    pos = 0
    for first, path in entries:
        receipt = read(path/'search.json')
        stage = D2/'staging'/path.name/'manifest.json'
        meta = read(stage)
        assert receipt['identity']['package_sha256'] == sha(stage) and meta['four_word_selection'] and meta['save_all_hashes']
        assert meta['files']['parents-u32be.bin'] == parents['parents_sha256'] and meta['n'] == 28
        assert receipt['status'] == 'PASS' and receipt['n'] == 28 and receipt['bounds_sha256'] == sha(audit)
        assert first == pos == meta['first'] and receipt['end_parent'] == meta['end']
        pos = receipt['end_parent']
        assert receipt['hyperplanes'] == 2047 * (pos-first)
        binary = path/'observed.bin'
        assert sha(binary) == receipt['observed_sha256'] and binary.stat().st_size == 8 * receipt['observed_classes']
        keys = [k for (k,) in struct.iter_unpack('<Q', binary.read_bytes())]
        assert keys == sorted(set(keys)) and all(k in lookup for k in keys)
        observed.update(keys)
        for k in totals:totals[k] += receipt[k]
        ranges.append(dict(start=first,end=pos,path=str(path),receipt_sha256=sha(path/'search.json'),observed_sha256=sha(binary)))
    assert pos == parents['parents'] and observed == lookup.keys()
    report = dict(status='PASS', n=28, parents=pos, distinct_output_classes=len(observed),
                  direct_child_audit_sha256=sha(audit), parent_sample_sha256=sha(root/'sample.json'),
                  source_sha256=sha(Path(__file__)), **totals, ranges=ranges)
    dest = root/'audit.json'
    assert not dest.exists()
    dest.write_text(json.dumps(report,indent=2)+'\n')
    print(pos, len(observed), totals, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--finish',nargs='+',type=Path)
    args = parser.parse_args()
    assert __debug__ and sys.byteorder == 'little'
    if args.finish:finish(args.root,args.finish)
    else:prepare(args.root)
