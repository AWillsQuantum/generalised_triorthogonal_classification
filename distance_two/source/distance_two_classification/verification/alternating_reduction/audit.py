"""Realize the intrinsic alternating tensor with one full-support check and distinct columns."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2 / 'verification'))
from audit_through25 import rank
sys.path.insert(0, str(D2.parent / 'research/verification'))
from width import schedule


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def restrict_rows(rows):
    products = [x & y for x,y in combinations_with_replacement(rows,2)]
    basis = []
    selected = []
    for i,x in enumerate(rows):
        vector = sum(((x & p).bit_count() & 1) << j for j,p in enumerate(products))
        if rank([*basis,vector]) > len(basis):
            selected.append(i)
            basis.append(vector)
    return selected


def tensor(rows):
    return tuple((a&b&c).bit_count() % 2 for a,b,c in combinations_with_replacement(rows,3))


def reduce(n, checks, logical, intrinsic):
    assert all((x&y).bit_count()%2 == 0 for x,y in combinations_with_replacement(logical,2))
    selected = restrict_rows(logical)
    q = len(selected)
    assert q == intrinsic > 0
    original = [logical[i] for i in selected]
    rows = list(original)
    count = n
    gauge_check = None
    if n%2:
        last = 1 << (n-1)
        gauge_check = next(i for i,h in enumerate(checks) if h & last)
        h = checks[gauge_check]
        rows = [x ^ h if x & last else x for x in rows]
        assert all(x < last for x in rows)
        count -= 1
    multiplicities = Counter(sum((x>>j & 1)<<i for i,x in enumerate(rows)) for j in range(count))
    points = sorted(x for x,m in multiplicities.items() if m%2)
    m = len(points)
    reduced = [sum((x>>i & 1)<<j for j,x in enumerate(points)) for i in range(q)]
    unit = (1<<m)-1
    assert 2*(q+1) <= m <= n-n%2 and not m%2
    assert rank([*reduced,unit]) == q+1 and restrict_rows(reduced) == list(range(q))
    assert tensor(reduced) == tensor(original) and any(tensor(original))
    assert all((x&y).bit_count()%2 == 0 for x,y in combinations_with_replacement([*reduced,unit],2))
    assert len({sum((x>>j & 1)<<i for i,x in enumerate(reduced)) for j in range(m)}) == m
    assert m*(m-1)//2 > 0
    return dict(n=m,k=q,logical_rows=reduced,check_rows=[unit],N=q+1,w=q+1,
                selected_indices=selected,source_gauge_check=gauge_check)


def literal_witness(result):
    n,q = result['n'],result['k']
    matrix = [format(x,f'0{n}b')[::-1] for x in result['logical_rows']+result['check_rows']]
    execution = schedule(matrix,q,list(range(1,n+1)))
    assert execution['width'] == result['w'] and execution['live_rows'][-1] == q+1
    return dict(result,matrix=matrix,schedule=execution)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    assert __debug__ and not args.output.exists()
    datasets = {}
    witnesses = {}
    for filename in ('frontier-through27.json','frontier-through28-projective-partial.json','frontier-interval31.json'):
        path = D2/'results'/filename
        data = json.loads(path.read_bytes())['protocols']
        alternating = {}
        strict = 0
        examples = {}
        for row in data:
            k,n,q = row['k'], row['n'], row['intrinsic_k']
            matrix = [int(x[::-1],2) for x in row['generator_matrix_rows']]
            logical = matrix[:k]
            if any((x&y).bit_count()%2 for x,y in combinations_with_replacement(logical,2)):
                continue
            key = row['output_id']
            transformed = reduce(n,matrix[k:],logical,q)
            old = (n,row['N'],row['w'])
            new = tuple(transformed[x] for x in ('n','N','w'))
            assert all(x<=y for x,y in zip(new,old))
            if new != old:
                strict += 1
                if key not in examples or new[0] < examples[key]['n']:
                    examples[key] = dict(literal_witness(transformed), source_n=n,source_N=row['N'],source_w=row['w'])
            if 'through' in filename:
                assert new == old and key not in alternating
            alternating[key] = new
        datasets[filename] = dict(sha256=sha(path),frontier_rows=len(data),alternating_classes=len(alternating),
                                  strictly_improved_rows=strict)
        if examples:
            witnesses[filename] = examples
    raw = D2/'results/engaging/projective-descent-6dd9531222dd5d1c-n28'
    ancestry = D2/'verification/projective_stream/n28-q10-audit.json'
    chain = json.loads(ancestry.read_bytes())
    assert chain['status']=='PASS'
    for k in (10,11,12,13):
        path = raw/f'q{k:02}-raw.jsonl'
        proof = raw/f'q{k:02}-ledger.proof.json'
        assert json.loads(proof.read_bytes())['raw_sha256'] == sha(path)
        if k in (10,11):
            assert sha(path)==next(v['raw_sha256'] for v in chain['levels'] if v['k']==k)
        counts = Counter()
        inspected = degenerate = 0
        for line in path.open():
            row = json.loads(line)
            if row['kind'] != 'raw_candidate': continue
            inspected += 1
            q = row['intrinsic_k']
            if q==k: continue
            assert q<k
            degenerate += 1
            result = reduce(row['n'],row['check_rows'],row['logical_rows'],q)
            counts[(q,result['n'])] += 1
            if len(witnesses.setdefault(path.name,[])) < 3:
                witnesses[path.name].append(literal_witness(result))
        assert inspected in {10: [835370], 11: [96825], 12: [4366], 13: [158]}[k]
        datasets[path.name] = dict(sha256=sha(path),proof_sha256=sha(proof),inspected=inspected,
                                   strictly_improved_degenerate=degenerate,reduced_intrinsic_and_length=[
                                       [q,m,c] for (q,m),c in sorted(counts.items())])
    output = dict(schema='d2-alternating-single-unit-reduction-v1',status='PASS',exact_distance=2,
                  proof_sha256=sha(HERE/'PROOF.md'),source_sha256=sha(Path(__file__)),ancestry_sha256=sha(ancestry),
                  datasets=datasets,examples=witnesses)
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    print({p:(v['strictly_improved_degenerate'] if 'inspected' in v else v['alternating_classes']) for p,v in datasets.items()})


if __name__=='__main__':
    main()
