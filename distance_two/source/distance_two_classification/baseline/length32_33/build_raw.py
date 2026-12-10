"""Build the length-32/33 nonunit profile from the pinned length-31 raw sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('parent_binary',type=Path)
    p.add_argument('output',type=Path);a=p.parse_args();parent=a.parent_binary.resolve()
    receipt=parent.with_suffix('.build.json');record=json.loads(receipt.read_bytes());old=record['inputs']
    assert sha(parent)==record['binary_sha256']
    original=Path(next(x for x in old['command'] if x.endswith('/length30_31/raw_worker.cpp')))
    marked=original.parent/'marked_code_canonical.cpp'
    for file in [original,marked,marked.with_suffix('.hpp')]:
        key='distance_two_classification/baseline/length30_31/'+file.name
        assert sha(file)==old['sources'][key]
    for f,h in {**old['native_objects'],**old['bliss_headers']}.items():assert sha(f)==h
    for f in old['command']:
        if f.endswith('/libbliss.a'):assert sha(f)==old['bliss_library_sha256']
        if Path(f).is_file() and ('libgmp-' in Path(f).name or 'libgmp.' in Path(f).name):assert sha(f)==old['gmp_library_sha256']
    src=original.read_text()
    assert src.count('n > 31')==1 and src.count('std::stoull(argv[i])')==1
    src=src.replace('n > 31','n > 33').replace('raw-worker-length31','raw-worker-length33')
    anchor='        if (checks.size()>n/2'
    assert src.count(anchor)==1
    src=src.replace(anchor,'        if (n>=32 && checks.size()==1) throw std::runtime_error("Use the separate unit-check census for this profile");\n'+anchor)
    binary=a.output.resolve();binary.parent.mkdir(parents=True,exist_ok=True)
    derivative=binary.with_suffix('.cpp')
    if derivative.exists():assert derivative.read_text()==src
    else:derivative.write_text(src)
    args=[str(derivative) if x==str(original) else x for x in old['command'][:-1]]
    assert str(derivative) in args
    args[1:1]=['-I'+str(original.parent)]
    cmd=[*args,str(binary)]
    compiler=subprocess.check_output([cmd[0],'--version'],text=True).splitlines()[0]
    assert compiler==old['compiler']
    identity=dict(parent_receipt_sha256=sha(receipt),parent_binary_sha256=sha(parent),parent_sources_sha256=old['production_manifest_sha256'],
            derivative_source_sha256=sha(derivative),builder_sha256=sha(Path(__file__)),compiler=compiler,command=cmd,
            scope='Length through 33, k<=14, n>=32 restricted to nonunit checks. Separate unit method covers higher k.')
    dest=binary.with_suffix('.build.json')
    if dest.exists():
        stored=json.loads(dest.read_bytes());assert stored['inputs']==identity and stored['binary_sha256']==sha(binary);return
    temp=binary.with_name(binary.name+'.building-'+str(os.getpid()));subprocess.run([*args,str(temp)],check=True)
    temp.replace(binary);dest.write_text(json.dumps(dict(inputs=identity,binary_sha256=sha(binary)),indent=2)+'\n')
    print(binary,sha(binary))


if __name__=='__main__':main()
