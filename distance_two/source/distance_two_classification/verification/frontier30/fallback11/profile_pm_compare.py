"""Build and benchmark the portable q11 change-of-basis solver on known labels."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    p.add_argument('pin')
    p.add_argument('output',type=Path)
    p.add_argument('checked',type=Path)
    p.add_argument('home',type=Path)
    args=p.parse_args()
    stage=args.stage
    manifest=stage/'manifest.json'
    assert __debug__ and sha(manifest)==args.pin
    files=json.loads(manifest.read_bytes())
    assert all(sha(stage/name)==pin for name,pin in files.items())
    assert sha(Path(__file__))==files['profile_pm_compare.py']
    sys.path.insert(0,str(stage/'verification/unit_native_output'))
    import codec
    args.output.mkdir(parents=True,exist_ok=True)
    validate=stage/'verification/frontier30/fallback11'
    binary=args.output/'compare'
    package=args.home/'env/lib/python3.12/site-packages'
    subprocess.run([sys.executable,'-B',str(validate/'build.py'),'--checked',str(args.checked),
                    '--gmp-include',str(package/'gmpy2'),'--gmp-library',str(package/'gmpy2.libs/libgmp-a6f47472.so.10.5.0'),
                    '--cxx','/opt/cray/pe/gcc-native/14/bin/g++',str(binary)],check=True)
    cases=json.loads((stage/'cases.json').read_bytes())
    answers=[]
    for milliseconds in (125,1000):
        def check(case):
            rows=case['rows']
            assert codec.words(rows)==case['raw']
            assert len(rows)==codec.rank(rows)==11
            commands=' '.join(str(n) for n in [*case['raw'],*case['target']])+'\n'
            tick=time.monotonic()
            result=json.loads(subprocess.check_output([str(binary),str(milliseconds)],input=commands,text=True,timeout=90))
            if result['status']=='matched':
                basis=result['basis']
                assert case['same'] and len(basis)==codec.rank(basis)==11 and all(0<v<2048 for v in basis)
                assert codec.words(codec.transform(rows,basis))==case['target']
            else:
                assert result['status'] in ('unresolved','different_invariant')
                assert not(case['same'] and result['status']=='different_invariant')
            return dict(ordinal=case['ordinal'],same=case['same'],status=result['status'],seconds=time.monotonic()-tick)
        begin=time.monotonic()
        with ThreadPoolExecutor(max_workers=32) as pool:
            out=list(pool.map(check,cases))
        counts=Counter((r['same'],r['status']) for r in out)
        assert counts[True,'matched']>0 and counts[False,'matched']==0
        answers.append(dict(search_ms=milliseconds,workers=32,elapsed=time.monotonic()-begin,
                            counts=[dict(same=s,status=v,count=n) for (s,v),n in sorted(counts.items())],runs=out))
    result=dict(schema='d2-q11-portable-solver-performance-test-v1',status='PASS',manifest_sha256=args.pin,
                build_sha256=sha(binary.with_suffix('.build.json')),binary_sha256=sha(binary),measurements=answers,
                scope='Platform compatibility and performance test on preclassified positive and unequal target pairs. Results supply no new classification evidence.')
    pending=args.output/'profile.tmp'
    pending.write_text(json.dumps(result,indent=2)+'\n')
    pending.replace(args.output/'profile.json')


if __name__=='__main__':
    main()
