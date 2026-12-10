"""Independently compute contracted bilinear ranks for every representative, including basis changes."""
import argparse
from collections import Counter
from functools import reduce
import hashlib
import json
from operator import xor
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import changed, rank, sha

TARGETS = [35,49,53]


def spectrum(rows):
    # Enumerate every nonzero linear combination in ordinary binary order. The
    # bilinear matrix is computed from literal intersections on the physical support.
    products = [[a&b for b in rows] for a in rows]
    planes = [0]
    result = [0]*5
    for v in range(1,512):
        word=planes[v&(v-1)]^rows[(v&-v).bit_length()-1]
        planes.append(word)
        matrix=[sum(((p&word).bit_count()&1)<<j for j,p in enumerate(line)) for line in products]
        r=rank(matrix)
        assert r%2==0 and r<=8
        result[r//2]+=1
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    a=p.parse_args();assert __debug__ and not a.output.exists()
    catalog=HERE/'universe.json';doc=json.loads(catalog.read_bytes());assert doc['exact_orbit_mass_saturation']
    rows={r['catalog_entry']:r['protocol']['logical_rows'] for r in doc['records']}
    assert doc['through28_classes_needing_physical_test']==TARGETS
    targets=[spectrum(rows[t]) for t in TARGETS]
    tests=sorted(rows.items())
    rng=random.Random(20261209)
    for tag in TARGETS:
        for _ in range(5):
            basis=changed(9,rng)
            tests.append((tag,[reduce(xor,(r for j,r in enumerate(rows[tag]) if b>>j&1),0) for b in basis]))
    payload=''.join(' '.join(map(str,t))+'\n' for t in targets)
    payload+=''.join(' '.join(map(str,[i,*r]))+'\n' for i,(_,r) in enumerate(tests))
    source=HERE/'scan_ranks.cpp';exe=HERE/'scan-ranks'
    output=subprocess.check_output([str(exe)],input=payload,text=True).splitlines()
    assert output.pop()==f'complete {len(tests)}'
    actual={int(k):int(m) for k,m in (l.split() for l in output)}
    overlap={t:[] for t in TARGETS}
    for i,(tag,physical) in enumerate(tests):
        signature=spectrum(physical)
        expected=sum(1<<j for j,t in enumerate(targets) if t==signature)
        assert actual.get(i,0)==expected
        if i<len(rows):
            for j,t in enumerate(TARGETS):
                if expected>>j&1:overlap[t].append(tag)
    result=dict(status='PASS',catalog_sha256=sha(catalog),targets=TARGETS,spectra=targets,
                classes_with_identical_spectrum=overlap,controls=len(tests),compiler_binary_sha256=sha(exe),
                scanner_source_sha256=sha(source),verifier_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(overlap,flush=True)


if __name__=='__main__':
    main()
