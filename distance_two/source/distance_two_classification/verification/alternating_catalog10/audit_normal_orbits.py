"""Compare hyperplane permutations induced on physical columns with the transvection shortcut."""
from itertools import combinations
from pathlib import Path
import argparse
import json
import random
import struct
import subprocess

from check_arrays import HERE, sha
from extension_action import D2, read


def exchange(v,i,j):
    different=((v>>i)^(v>>j))&1
    return v^(different<<i)^(different<<j)


def direct(rows,n):
    unit=(1<<n)-1
    span=[0]
    for row in [*rows,unit]:
        span.extend([w^row for w in span])
    coordinates={v:i%2048 for i,v in enumerate(span)}
    assert len(coordinates)==4096
    generators=set()
    for word in span:
        if word.bit_count()!=4:
            continue
        positions=[j for j in range(n) if word>>j&1]
        i=positions[0]
        for j in positions[1:]:
            k,l=[x for x in positions if x not in (i,j)]
            images=tuple(coordinates[exchange(exchange(v,i,j),k,l)] for v in rows)
            generators.add(images)
    transitions=[]
    for images in generators:
        columns=[sum(((images[i]>>j)&1)<<i for i in range(11)) for j in range(11)]
        values=[0]
        for col in columns:
            values.extend([x^col for x in values])
        assert sorted(values)==list(range(2048)) and all(values[y]==x for x,y in enumerate(values))
        transitions.append(values)
    leaders=[-1]*2048
    for start in range(2048):
        if leaders[start]>=0:
            continue
        leaders[start]=start
        todo=[start]
        while todo:
            a=todo.pop()
            for perm in transitions:
                b=perm[a]
                if leaders[b]<0:
                    leaders[b]=start
                    todo.append(b)
    return leaders,len(generators)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    a=parser.parse_args()
    assert __debug__
    worker=HERE/'hyperplane-build/normal-orbit-dump'
    source=HERE/'normal_orbit_dump.cpp'
    subprocess.run(['c++','-std=c++20','-O3',str(source),'-o',str(worker)],check=True)
    sources={26:'restriction10-control26',28:'restriction10-selected28',30:'restriction10-physical30-pilot-parents'}
    examples=[];rng=random.Random(27329);datasets={}
    for n,name in sources.items():
        path=D2/'results'/name/'parents-u32be.bin'
        with path.open('rb') as stream:
            count=path.stat().st_size//44
            ids=sorted(rng.sample(range(count),20))
            for index in ids:
                stream.seek(44*index)
                rows=list(struct.unpack('>11I',stream.read(44)))
                examples.append((n,rows))
        datasets[n]=dict(sampled_indices=ids,parents_sha256=sha(path))
    inputs=''.join(' '.join(map(str,[n,*rows]))+'\n' for n,rows in examples)
    actual=subprocess.check_output([str(worker)],input=inputs,text=True).splitlines()
    generators=0
    for (n,rows),line in zip(examples,actual,strict=True):
        expected,size=direct(rows,n);generators+=size
        assert list(map(int,line.split()))==expected
    previous=D2/'results/restriction10-control26'
    old=read(previous/'audit.json')
    targets={h:i for h,i in struct.iter_unpack('<QI',(previous/'targets.bin').read_bytes())}
    assert old['status']=='PASS' and len(targets)==old['exact_output_classes']
    found=[h for h, in struct.iter_unpack('<Q',(a.directory/'observed.bin').read_bytes())]
    assert found==sorted(targets)
    witness={}
    for line in (a.directory/'hits.txt').read_text().splitlines():
        idx,h,*rows=map(int,line.split())
        assert targets[h]==idx and h not in witness and len(rows)==10
        witness[h]=rows
    assert witness.keys()==targets.keys()
    raw=a.directory/'verified-rows.bin'
    raw.write_bytes(b''.join(struct.pack('<10I',*witness[h]) for h in found))
    check=a.directory/'verified-hashes.bin'
    native=D2/'results/alternating10-physical28/hash-physical'
    subprocess.run([str(native),str(raw),str(check),'0',str(len(found))],check=True)
    assert check.read_bytes()==(a.directory/'observed.bin').read_bytes()
    counts=list(map(int,(a.directory/'counts.txt').read_text().split()))
    assert counts[:3]==[old['full_parent_count'],old['hyperplanes'],old['projective_hyperplanes']] and counts[-1]==len(found)
    assert counts[3]>=counts[4]>=counts[5]
    proof=dict(status='PASS',length=26,parents=counts[0],hyperplanes=counts[1],projective=counts[2],
        retained_normals=counts[3],full_dimension_retained=counts[4],distinct_classes=counts[5],
        physical_permutation_controls=len(examples),normals_verified=2048*len(examples),literal_generators=generators,
        sampled_parents=datasets,observed_sha256=sha(check),witness_rows_sha256=sha(raw),direct_control_sha256=sha(previous/'audit.json'),
        selector_sha256=sha(HERE/'parent_normal_orbits.hpp'),restriction_source_sha256=sha(HERE/'restrict_normal_orbits.cpp'),
        restriction_binary_sha256=sha(HERE/'hyperplane-build/restrict-normal-orbits'),control_binary_sha256=sha(worker),source_sha256=sha(Path(__file__)))
    (a.directory/'audit.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(counts,generators,flush=True)


if __name__=='__main__':
    main()
