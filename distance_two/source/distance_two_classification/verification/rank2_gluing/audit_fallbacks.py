"""Independent input/binary/source/basis admission for original GQ11 fallbacks."""
import argparse, hashlib, itertools, json
from pathlib import Path

D = Path(__file__).resolve().parents[2]
N = D / 'baseline/rank2_gluing/normalization'

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def rank(rows):
    basis = {}
    for x in rows:
        while x:
            bit = (x & -x).bit_length() - 1
            if bit in basis:
                x ^= basis[bit]
            else:
                basis[bit] = x
                break
    return len(basis)

def add(rows, x):
    y = 0
    for i, row in enumerate(rows):
        if x >> i & 1:
            y ^= row
    return y

def tensor(rows):
    q = len(rows)
    # Wire order: increasing greatest variable; singleton, pairs, triples.
    subsets = sorted((indices for degree in (1, 2, 3)
                      for indices in itertools.combinations(range(q), degree)),
                     key=lambda indices: (max(indices), len(indices), indices))
    coefficients = []
    for indices in subsets:
        value = (1 << 30) - 1
        for i in indices:
            value &= rows[i]
        coefficients.append(value.bit_count() & 1)
    return [sum(b << j for j, b in enumerate(coefficients[i:i+64]))
            for i in range(0, len(coefficients), 64)]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--publication', type=Path, action='append', required=True)
    p.add_argument('--publication-sha256', action='append', required=True)
    p.add_argument('--audit', type=Path, action='append', required=True)
    p.add_argument('--audit-sha256', action='append', required=True)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    assert __debug__ and not a.output.exists()
    assert len(a.publication) == len(a.publication_sha256)
    assert len(a.audit) == len(a.audit_sha256)
    targets = {}
    audit_pins = {}
    for folder, pin in zip(a.audit, a.audit_sha256, strict=True):
        assert sha(folder/'audit.json') == pin
        report = read(folder/'audit.json')
        assert report['status'] == 'PASS'
        assert sha(folder/'fallbacks.jsonl') == report['fallbacks_sha256']
        count = 0
        for line in (folder/'fallbacks.jsonl').open():
            t = json.loads(line)
            key = (t['level'], t['index'])
            if key in targets:
                assert targets[key] == t
            targets[key] = t
            count += 1
        assert count == report['unresolved_fallback_records']
        audit_pins[str(folder.resolve().relative_to(D))] = pin
    workers = {}
    for site in ('local', 'engaging'):
        path = D/f'baseline/length30_31/build-{site}/tensor-worker-length31'
        buildpath = path.with_suffix('.build.json')
        build = read(buildpath)
        assert sha(path) == build['binary_sha256']
        for rel, digest in build['inputs']['sources'].items():
            assert sha(D.parent/rel) == digest
        workers[sha(path)] = sha(buildpath)
    admitted = {}
    publication_pins = {}
    for path, pin in zip(a.publication, a.publication_sha256, strict=True):
        assert sha(path) == pin
        publication = read(path)
        assert publication['status'] == 'PASS'
        identity = publication['identity']
        assert workers[identity['binary_sha256']] == identity['build_sha256']
        for rel, digest in identity['sources'].items():
            source = D/rel if '/' in rel else N/rel
            assert sha(source) == digest
        for row in publication['records']:
            key = (row['level'], row['index'])
            target = targets[key]
            assert target['q'] == 11
            raw = target['raw']
            cache = path.parent/'cache'/row['cache']
            assert sha(cache) == row['cache_sha256']
            receipt = read(cache)
            assert receipt['schema'] == 'd2-rank2-original-fallback-anchor-v1'
            assert receipt['inputs'] == dict(n=30, r=2, k=raw['k'], q=11,
                check_rows=raw['check_rows'], logical_rows=raw['logical_rows'],
                identity=identity)
            result = receipt['result']
            assert result['intrinsic_k'] == 11
            assert result['canonicalization'] == 'pairing-product-graph-v1'
            basis = result['witness']['basis_in_logical_rows']
            assert basis == row['basis_in_logical_rows']
            assert len(basis) == rank(basis) == 11
            assert all(type(x) is int and 0 < x < 1 << raw['k'] for x in basis)
            words = tensor([add(raw['logical_rows'], x) for x in basis])
            assert words == result['output_words'] == row['output_words']
            oid = 'GQ11_' + ''.join(f'{x:016x}' for x in words)
            assert oid == row['output_id']
            if key in admitted:
                assert admitted[key] == oid
            admitted[key] = oid
        publication_pins[str(path.resolve().relative_to(D))] = pin
    result = dict(schema='d2-rank2-fallback-independent-admission-v1',status='PASS',
        admitted_records=len(admitted),original_classes=len(set(admitted.values())),
        unresolved_records=len(targets)-len(admitted),audit_pins=audit_pins,
        publication_pins=publication_pins,compiled_workers=workers,
        source_sha256=sha(Path(__file__).resolve()),
        scope='Original canonicalizer equality relies on the separately reviewed exact graph; every actual binary/build/source map, input matrix and physical output basis is replayed here. Missing records remain unresolved.')
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))

if __name__ == '__main__':
    main()
