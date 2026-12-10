"""Compare the fast selector to literal definitions in physical coordinates."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import argparse
import json
import random
import struct
import subprocess

from check_arrays import HERE, sha


def span(rows):
    words = {0}
    for row in rows:
        words |= {v ^ row for v in words}
    return words


def decide(rows, normal, fours, n, parent):
    unit = (1<<n)-1
    pivot = normal.bit_length()-1
    child = [row ^ (rows[pivot] if normal >> j & 1 else 0)
             for j, row in enumerate(rows) if j != pivot]
    child_space = span([unit, *child])
    assert len(child_space) == 2048 and child_space < parent
    dual_four = [y for y in fours if y not in child_space and all((y & v).bit_count()%2 == 0 for v in child)]
    if not dual_four:
        return True, 'empty'
    def signature(y):
        counts = Counter((y & z).bit_count() for z in dual_four if z != y)
        return (counts[3], counts[2], counts[1])
    marks = {y: signature(y) for y in dual_four}
    best = min(marks.values())
    minimum = [y for y in marks if marks[y] == best]
    accepted = any(y in parent for y in minimum)
    return accepted, ('accept' if accepted else 'reject') + ('_tie' if len(minimum)>1 else '_single')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    binary=HERE/'hyperplane-build/selection-signature-control'
    src=HERE/'selection_signature_control.cpp'
    subprocess.run(['c++','-std=c++20','-O3',str(src),'-o',str(binary)],check=True)
    root=HERE.parents[1]/'results'
    inputs={26:root/'restriction10-control26/parents-u32be.bin',28:root/'restriction10-selected28/parents-u32be.bin',
            30:root/'restriction10-physical30-pilot-parents/parents-u32be.bin'}
    rng=random.Random(4156301)
    queries=[]; expected=[]; covered=Counter()
    for n, path in inputs.items():
        data=path.read_bytes()
        fours=[sum(1<<i for i in c) for c in combinations(range(n),4)]
        for ordinal in [0,1,*rng.sample(range(2,len(data)//44),6)]:
            original=list(struct.unpack_from('>11I',data,44*ordinal))
            normals=[1,2,2047,*rng.sample(range(3,2047),5)]
            order=list(range(n));rng.shuffle(order)
            def permute(word):return sum(((word>>old)&1)<<new for new,old in enumerate(order))
            # Shear row 0 by row 1, swap rows 2 and 3, and add the unit to row 4.
            # Normal coefficients transform by the same elementary row operations.
            changed=[permute(v) for v in original]
            changed[0]^=changed[1];changed[2],changed[3]=changed[3],changed[2];changed[4]^=(1<<n)-1
            def change_normal(v):
                v^=(v>>1)&1
                diff=((v>>2)^(v>>3))&1
                return v^(diff<<2)^(diff<<3)
            transformed=[change_normal(v) for v in normals]
            original_answers=None
            for rows, forms in [(original,normals),(changed,transformed)]:
                parent=span([(1<<n)-1,*rows])
                assert len(parent)==4096
                labels=[decide(rows,f,fours,n,parent) for f in forms]
                if original_answers is None:original_answers=labels
                else:assert labels==original_answers
                covered.update(label for _,label in labels)
                expected.extend(int(value) for value,_ in labels)
                queries.append(' '.join(map(str,[n,*rows,len(forms),*forms])))
    reply=subprocess.check_output([str(binary)],input='\n'.join(queries)+'\n',text=True)
    assert list(map(int,reply.split())) == expected and min(expected)==0 and max(expected)==1
    report=dict(status='PASS',normals=len(expected),cases=dict(covered),lengths=list(inputs),
                random_seed=4156301,source_sha256=sha(Path(__file__)),selector_sha256=sha(HERE/'fourword_selector.hpp'),
                native_source_sha256=sha(src),native_sha256=sha(binary),parents_sha256={n:sha(p) for n,p in inputs.items()})
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(len(expected),dict(covered),flush=True)


if __name__=='__main__':
    main()
