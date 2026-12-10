"""Relate published nonalternating output IDs to the bounded normalizer by explicit basis maps."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import sys

from group_raw import read, sha

D2 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(D2 / 'verification/intrinsic_normalization'))
from independent_audit import image, native, terms


def normalize(entries):
    executable = D2 / 'verification/intrinsic_normalization/normalize'
    answers = native(executable, [(q, words) for _, q, words in entries])
    verified = []
    for (oid, q, words), answer in zip(entries, answers, strict=True):
        assert answer['q'] == q and (answer['bounded'] or q > 10)
        if answer['bounded']:
            assert image(q, words, answer['basis']) == answer['words']
            key = str(q) + '_' + ''.join(f'{v:016x}' for v in answer['words'])
            verified.append((oid, key, answer['basis']))
        else:
            verified.append((oid, None, None))
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('frontiers', nargs='+', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    assert __debug__ and args.workers > 0 and not args.output.exists()
    pairs = {}
    costs = defaultdict(set)
    sources = {}
    for path in args.frontiers:
        sources[str(path.resolve().relative_to(D2))] = sha(path)
        document=json.loads(gzip.decompress(path.read_bytes())) if path.suffix=='.gz' else read(path)
        for row in document['protocols']:
            q = row['intrinsic_k']
            logical = [int(v[::-1], 2) for v in row['generator_matrix_rows'][:row['k']]]
            if all((x & y).bit_count() % 2 == 0 for i, x in enumerate(logical) for y in logical[:i+1]):
                continue
            oid, words = row['output_id'], row['output_words']
            assert oid.startswith(('GQ', 'Q')) and oid.split('_')[1] == ''.join(f'{v:016x}' for v in words)
            assert any(len(set(term)) < 3 and words[i//64] >> (i%64) & 1 for i, term in enumerate(terms(q)))
            assert pairs.setdefault(oid, (q, words)) == (q, words)
            costs[oid].add((row['n'], row['N'], row['w']))
    entries = [(oid, *v) for oid, v in sorted(pairs.items())]
    batches = [entries[i:i+32] for i in range(0, len(entries), 32)]
    normalized, fallback = {}, []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for batch in pool.map(normalize, batches):
            for oid, key, basis in batch:
                if key is None:
                    fallback.append(oid)
                else:
                    assert key not in normalized
                    normalized[key] = dict(output_id=oid, basis=basis, costs=sorted(costs[oid]))
    module = D2 / 'verification/intrinsic_normalization'
    result = dict(status='PASS', scope='Nonalternating output identities and attained costs in the named input files',
                  input_frontiers=sources, named_classes=len(entries), bounded=normalized, unbounded=fallback,
                  verifier_sha256=sha(module/'independent_audit.py'), source_sha256=sha(Path(__file__)),
                  native_sha256=sha(module/'normalize'), native_source_sha256=sha(module/'normalize.cpp'))
    args.output.write_bytes(gzip.compress(json.dumps(result, separators=(',', ':')).encode(), mtime=0))
    print(len(entries), len(normalized), len(fallback), flush=True)


if __name__ == '__main__':
    main()
