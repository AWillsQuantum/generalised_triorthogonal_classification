"""Build the coefficient normalizer against the campaign's guarded Bliss library."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    src,out,checked,gmp_inc,gmp=map(Path,sys.argv[1:])
    m=src/'manifest.json';assert src.name=='intrinsic-'+sha(m)[:16]
    for name,h in json.loads(m.read_bytes()).items():assert sha(src/name)==h
    library=checked/'libbliss-checked.a';c=json.loads((checked/'build.json').read_bytes())
    assert c['library_sha256']==sha(library)
    binary=out/'normalize';receipt=binary.with_suffix('.build.json')
    args=['g++','-O3','-std=c++20','-DBLISS_USE_GMP','-I'+str(checked/'include'),'-I'+str(gmp_inc),str(src/'normalize.cpp'),str(library),str(gmp),'-o',str(binary)]
    identity=dict(manifest_sha256=sha(m),source_sha256=sha(src/'normalize.cpp'),bliss_sha256=sha(library),
        checked_library_provenance_sha256=sha(checked/'build.json'),gmp_sha256=sha(gmp),args=args,
        compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0])
    if receipt.exists():
        r=json.loads(receipt.read_bytes())
        assert r['inputs']==identity and r['binary_sha256']==sha(binary)
        return
    subprocess.run(args,check=True)
    receipt.write_text(json.dumps(dict(inputs=identity,binary_sha256=sha(binary)),indent=2)+'\n')


if __name__=='__main__':main()
