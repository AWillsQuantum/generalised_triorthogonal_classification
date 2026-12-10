"""Force one cancellation in each even nonunit or radical-degenerate alternating witness."""
from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys
from audit import D2, HERE, literal_witness, rank, reduce, restrict_rows, sha, tensor


def radical_vector(rows):
    products = [a&b for a,b in combinations_with_replacement(rows,2)]
    pivots = {}
    for row in rows:
        image = sum(((row&p).bit_count()%2)<<i for i,p in enumerate(products))
        word = row
        while image:
            bit = image.bit_length()-1
            if bit not in pivots:
                pivots[bit] = image,word
                break
            value,physical = pivots[bit]
            image ^= value
            word ^= physical
        if not image:
            assert all((word&p).bit_count()%2 == 0 for p in products)
            return word
    raise ValueError('No radical')


def force(n,checks,logical,q):
    assert n%2 == 0
    unit = (1<<n)-1
    move = next((h for h in checks if 0<h<unit),None)
    if move is None:
        assert checks == [unit] and q<len(logical)
        move = radical_vector(logical)
    assert 0<move<unit
    i,j = move&-move, (unit^move)&-(unit^move)
    indices = restrict_rows(logical)
    assert len(indices)==q
    basis = [logical[t] for t in indices]
    adjusted = [x^move if bool(x&i)!=bool(x&j) else x for x in basis]
    assert tensor(adjusted)==tensor(basis)
    assert all(bool(x&i)==bool(x&j) for x in adjusted)
    result = reduce(n,[unit],adjusted,q)
    assert result['n']<=n-2
    return dict(result,selected_indices=indices,source_move=move,forced_pair=[i.bit_length(),j.bit_length()])


def main():
    out = Path(sys.argv[1])
    assert __debug__ and not out.exists()
    datasets = {}
    witnesses = {}
    proof_files = [HERE/'PROOF.md',HERE/'STRICT_EVEN.md',HERE/'audit.py',Path(__file__),HERE/'physical-controls.json']
    rawdir = D2/'results/engaging/projective-descent-6dd9531222dd5d1c-n28'
    for k in (10,11,12,13):
        raw = rawdir/f'q{k:02}-raw.jsonl'
        prior = json.loads((HERE/'physical-controls.json').read_bytes())['datasets'][raw.name]
        assert sha(raw) == prior['sha256']
        histogram = Counter()
        for line in raw.open():
            r = json.loads(line)
            if r['kind']!='raw_candidate' or r['intrinsic_k']==k:
                continue
            v = force(28,r['check_rows'],r['logical_rows'],r['intrinsic_k'])
            histogram[v['n']] += 1
            if raw.name not in witnesses:
                witnesses[raw.name]=literal_witness(v)
        assert sum(histogram.values())==prior['strictly_improved_degenerate']
        datasets[raw.name]=dict(raw_sha256=sha(raw),witnesses=sum(histogram.values()),length_counts=histogram)
    # Exercise the independent nonconstant-check branch on actual nonunit physical candidates.
    candidates = D2/'results/wide32-resolved'
    tested = Counter()
    for f in sorted(candidates.glob('projective-task-*.json')):
        if sum(tested.values())>=125:
            break
        digest = sha(f)
        for r in json.loads(f.read_bytes())['candidates']:
            rows = r['logical_rows']
            if any((a&b).bit_count()%2 for a,b in combinations_with_replacement(rows,2)):
                continue
            v = force(r['n'],r['check_rows'],rows,r['intrinsic_k'])
            tested[(f.name,digest)] += 1
            if 'n32-nonunit' not in witnesses:
                witnesses['n32-nonunit'] = literal_witness(v)
    assert tested
    result=dict(schema='d2-alternating-forced-pair-shortening-v1',status='PASS',exact_distance=2,
                evidence={str(p.relative_to(D2)):sha(p) for p in proof_files},
                unit_degenerate=datasets,nonunit_controls=[dict(receipt=p,sha256=h,rows=c) for (p,h),c in tested.items()],
                examples=witnesses)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(sum(d['witnesses'] for d in datasets.values()), sum(tested.values()), flush=True)


if __name__=='__main__':
    main()
