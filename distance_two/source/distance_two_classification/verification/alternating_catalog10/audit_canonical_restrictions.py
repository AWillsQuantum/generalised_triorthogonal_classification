"""Check that compact parent keys recover the same restricted output orbits as original physical rows."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import io
import json
import mmap
import random
import struct
import subprocess
import tempfile
import zstandard

from check_arrays import HERE, sha
from extension_action import D2, read


def contains(mapping,key):
    lo=0;hi=len(mapping)//56
    while lo<hi:
        mid=(lo+hi)//2
        if mapping[56*mid:56*(mid+1)]<key:
            lo=mid+1
        else:
            hi=mid
    return mapping[56*lo:56*(lo+1)]==key


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    args=parser.parse_args(); assert __debug__
    control=D2/'baseline/projective_compact/pilot-q11-1024'
    inputs=read(control/'contract.json')
    assert inputs['n']==30 and inputs['k']==11 and inputs['representative_rule']=='canonical-full-rref-drop-leading-row-unit-v1'
    for name,digest in inputs['files'].items():
        assert sha(control/name)==digest
    keyfile=args.root/'covered-canonical-keys-u32be.bin'
    keyspec=read(args.root/'canonical-key-audit.json')
    assert sha(keyfile)==keyspec['keys_sha256'] and keyfile.stat().st_size==56*keyspec['sorted_distinct_canonical_keys']
    sources=read(args.root/'audit.json')['sources']
    original,=[D2/path for path,row in sources.items() if row['compressed_sha256']==inputs['original_zstd_sha256']]
    assert sha(original)==inputs['original_zstd_sha256']
    match=set(inputs['selected_native_range_indices'])
    original_rows={}; digest=hashlib.sha256()
    with original.open('rb') as f,zstandard.ZstdDecompressor().stream_reader(f) as z,io.BufferedReader(z) as lines:
        for index,line in enumerate(lines):
            digest.update(line)
            if index in match:
                record=json.loads(line)
                key=struct.pack('>14I',*record['key'])
                assert key not in original_rows
                original_rows[key]=struct.pack('>11I',*record['logical_rows'])
    assert digest.hexdigest()==inputs['native_stdout_sha256'] and len(original_rows)==len(match)==1024
    canonical_rows=control/'logical-u32be.bin'
    native=HERE/'hyperplane-build/restrict-normal-orbits'
    target=D2/'results/restriction10-selected28/targets.bin'
    rows=[]
    with keyfile.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mapping:
        with (control/'canonical.bin').open('rb') as stream,canonical_rows.open('rb') as physical:
            for rec in iter(lambda:stream.read(72),b''):
                assert len(rec)==72 and rec[:56] in original_rows and contains(mapping,rec[:56])
                # The first of twelve RREF rows has the leading physical pivot and can be replaced by the unit.
                assert rec[12:56]==physical.read(44)
                rows.append(original_rows[rec[:56]])
            assert not physical.read(1)
    indices=sorted(random.Random(742613).sample(range(len(rows)),64))
    with tempfile.TemporaryDirectory(dir=args.root) as folder:
        tmp=Path(folder);source=tmp/'native.bin';source.write_bytes(b''.join(rows))
        def compare(i):
            observations=[]
            for name,file in [('original',source),('canonical',canonical_rows)]:
                out=tmp/f'{name}-{i}.bin';hits=tmp/f'{name}-{i}.txt'
                counts=list(map(int,subprocess.check_output([str(native),'30',str(file),str(i),'1',str(target),str(hits),str(out)],text=True).split()))
                observations.append((counts,out.read_bytes()))
            assert observations[0]==observations[1]
            return len(observations[0][1])//8
        with ThreadPoolExecutor(max_workers=3) as pool:
            sizes=list(pool.map(compare,indices))
    assert sum(sizes)>0
    proof=dict(status='PASS',canonical_key_membership_checks=1024,canonical_row_encoding_checks=1024,
        physically_compared_parents=len(indices),nonempty_compared_parents=sum(bool(s) for s in sizes),sum_of_distinct_outputs_per_parent=sum(sizes),
        tested_indices=indices,compact_pilot_contract_sha256=sha(control/'contract.json'),pilot_keys_sha256=sha(keyfile),
        restriction_binary_sha256=sha(native),source_sha256=sha(Path(__file__)))
    (args.root/'canonical-restriction-control.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(len(rows),len(sizes),sum(sizes),flush=True)


if __name__=='__main__':
    main()
