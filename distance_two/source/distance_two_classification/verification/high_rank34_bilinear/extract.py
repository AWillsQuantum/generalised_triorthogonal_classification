"""Extract every check space outside the bilinear test from the sealed rank-eight census."""
from itertools import combinations_with_replacement
import json
from pathlib import Path
import struct
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"analysis"))
from propose_logical_pruning import nullspace


if __name__=="__main__":
    result=ROOT/"results/high-rank34-bilinear"
    source=ROOT/"results/check-shorten34-r8-r9/rank-08-classes-u64be.bin"
    coefficients=(result/"rank-08-coefficients-u16be.bin").read_bytes()
    records=[]
    assert source.stat().st_size==len(coefficients)*32
    with source.open("rb") as f:
        for i,(c,) in enumerate(struct.iter_unpack(">H",coefficients)):
            if c!=65534: continue
            f.seek(i*64)
            h=struct.unpack(">8Q",f.read(64))
            d=len(nullspace([a&b for a,b in combinations_with_replacement(h,2)],34))-8
            records.append(dict(index=i,check_rows=h,quotient_dimension=d))
    assert len(records)==208
    data=(json.dumps(records)+"\n").encode()
    path=result/"unresolved-checks.json"
    if path.exists(): assert path.read_bytes()==data
    else: path.write_bytes(data)
