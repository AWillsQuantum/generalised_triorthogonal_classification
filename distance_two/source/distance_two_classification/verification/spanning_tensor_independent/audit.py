"""Independent explicit tensor replay and hostile GL tests for the small graph."""
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import time

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
WORK = D2/'verification/spanning_tensor'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rank(vectors):
    basis = {}
    for word in vectors:
        while word:
            p = (word & -word).bit_length()-1
            if p not in basis:
                basis[p] = word
                break
            word ^= basis[p]
    return len(basis)


def combine(rows, v):
    result = 0
    for i, row in enumerate(rows):
        if v >> i & 1:
            result ^= row
    return result


def verify(rows, out):
    pairs = list(itertools.combinations_with_replacement(range(len(rows)), 2))
    slices = [sum(((row & rows[i] & rows[j]).bit_count() % 2) << p
                  for p, (i, j) in enumerate(pairs)) for row in rows]
    q = rank(slices)
    assert out['q'] == q
    if not out['grouped']:
        return
    basis = out['basis_in_logical_rows']
    assert len(basis) == q and all(0 < b < 1 << len(rows) for b in basis)
    assert rank([combine(slices, b) for b in basis]) == q
    transformed = [combine(rows, b) for b in basis]
    # Independently construct every ordered cubic entry. The diagonal and
    # pair entries have the repeated-index identities of physical parity tensors.
    tensor = {(a,b,c): (transformed[a] & transformed[b] & transformed[c]).bit_count() % 2
              for a in range(q) for b in range(q) for c in range(q)}
    coefficients = []
    for c in range(q):
        coefficients.append(tensor[c,c,c])
        for a in range(c):
            assert tensor[a,a,c] == tensor[a,c,c]
            coefficients.append(tensor[a,a,c])
        coefficients.extend(tensor[a,b,c] for a in range(c) for b in range(a+1,c))
    words = [sum(bit << j for j,bit in enumerate(coefficients[i:i+64]))
             for i in range(0,len(coefficients),64)]
    assert words == out['key']


def main():
    fixture_path = D2/'verification/canonical_scaling/q14/fixture30.json'
    fixture = json.loads(fixture_path.read_text())
    rng = random.Random(140028)
    specimens = []
    groups = []
    for label, original in [
            ('real_n30_q14', fixture['logical_rows']),
            ('nonalternating_q6', [1,2,4,8,16,32]),
            ('q5_with_radical', [1,2,4,8,16,96]),
            ('CCZ_with_radical', [0b10101010,0b11001100,0b11110000,0b1100000000])]:
        indices = []
        for trial in range(33):
            rows = list(original)
            if trial:
                for _ in range(10*len(rows)):
                    a,b = rng.sample(range(len(rows)),2)
                    rows[a] ^= rows[b]
                permutation = list(range(max(rows).bit_length()))
                rng.shuffle(permutation)
                rows = [sum(((row>>i)&1)<<p for i,p in enumerate(permutation)) for row in rows]
            indices.append(len(specimens)); specimens.append(rows)
        groups.append((label,indices))
    specimens.append(fixture['basis_changed_and_permuted_rows'])
    groups[0][1].append(len(specimens)-1)
    data = ''.join(' '.join(map(str,rows))+'\n' for rows in specimens)
    started = time.monotonic()
    proc = subprocess.run([str(WORK/'group'),'128'],input=data,text=True,capture_output=True,check=True)
    outputs = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(outputs) == len(specimens)
    for rows,out in zip(specimens,outputs,strict=True):
        verify(rows,out)
    for label, indices in groups:
        first = outputs[indices[0]]
        assert first['grouped']
        for index in indices:
            assert all(outputs[index][k] == first[k] for k in ['grouped','q','primal','vertices','key'])
    # The cap decision is itself basis independent. At cap 1 none of these
    # dimensions can span; this exercises the explicit, non-key fallback.
    capped = subprocess.run([str(WORK/'group'),'1'],input=data,text=True,capture_output=True,check=True)
    capped_outputs = [json.loads(line) for line in capped.stdout.splitlines()]
    assert len(capped_outputs)==len(specimens) and all(not x['grouped'] for x in capped_outputs)
    expected = json.loads((WORK/'fixture30-small-graph.json').read_text())
    assert outputs[0] == expected
    result = dict(status='PASS',cases=len(specimens),groups={label:len(ids) for label,ids in groups},
                  each_case_full_ordered_tensor_replayed=True,radical_quotient_basis_verified=True,
                  GL_and_coordinate_permutation_invariant=True,cap_failure_invariant=True,
                  real_q14=dict(primal=outputs[0]['primal'],vertices=outputs[0]['vertices'],key=outputs[0]['key']),
                  elapsed_seconds=time.monotonic()-started,
                  inputs={str(p):sha(p) for p in [Path(__file__),WORK/'group.cpp',WORK/'group',fixture_path]})
    (HERE/'audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
