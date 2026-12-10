"""Extract the unresolved ten-dimensional catalog hashes from a pinned minimum-weight interval."""
import argparse
from array import array
import json
from pathlib import Path
import struct
import sys

from check_arrays import HERE, LAYOUT, header, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bounds',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and sys.byteorder=='little' and not args.output.exists()
    bounds=json.loads((args.bounds/'bounds.json').read_bytes())
    assert bounds['status']=='PASS' and bounds['complete_catalog_invariant_replayed']
    low=args.bounds/'lower-bounds-u8.bin';high=args.bounds/'upper-bounds-u8.bin'
    for path in (low,high): assert sha(path)==bounds['files'][path.name]
    hashes=HERE/'source/hashes.npy'
    assert sha(hashes)==json.loads((HERE/'source.json').read_bytes())['files']['hashes.npy']['sha256']
    values=array('Q')
    with hashes.open('rb') as stream:
        stream.seek(header(hashes,LAYOUT['hashes']))
        values.fromfile(stream,LAYOUT['hashes'][1][0])
        assert not stream.read(1)
    args.output.mkdir(parents=True)
    target=args.output/'targets.bin';count=0
    with target.open('wb') as f:
        for i,(lo,hi,key) in enumerate(zip(low.read_bytes(),high.read_bytes(),values,strict=True)):
            if lo!=hi:
                assert (lo,hi)==(30,32)
                f.write(struct.pack('<QI',key,i));count+=1
    assert count==bounds['remaining_classes']
    result=dict(targets=count,targets_sha256=sha(target),hashes_sha256=sha(hashes),
                bounds_sha256=sha(args.bounds/'bounds.json'),source_sha256=sha(Path(__file__)))
    (args.output/'manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    print(count,flush=True)


if __name__=='__main__':main()
