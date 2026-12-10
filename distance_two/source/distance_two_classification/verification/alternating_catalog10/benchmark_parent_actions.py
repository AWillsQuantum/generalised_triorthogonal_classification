"""Measure how many extra selected normals a full marked-code automorphism computation removes."""
from collections import Counter
from pathlib import Path
import argparse
import json
import random
import struct
import subprocess
import time

from check_arrays import HERE, sha
from extension_action import D2, read


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    assert __debug__ and not a.output.exists()
    recipe=D2/'baseline/selfdual_descent/build/worker.build.json'
    original=read(recipe)
    cmd=original['inputs']['command'].copy()
    for name,digest in original['inputs']['objects'].items():
        assert sha(Path(name))==digest
    q=HERE
    source=q/'full_parent_actions.cpp'
    native=q/'hyperplane-build/full-parent-actions'
    cmd[cmd.index(next(v for v in cmd if v.endswith('/worker.cpp')))]=str(source)
    cmd[-1]=str(native)
    subprocess.run(cmd,check=True)
    data={}
    for n,folder in [(26,'restriction10-control26'),(28,'restriction10-selected28'),(30,'restriction10-physical30-pilot-parents')]:
        path=D2/'results'/folder/'parents-u32be.bin'
        count=path.stat().st_size//44
        sample=sorted(random.Random(264053).sample(range(count),min(count,768)))
        lines=[]
        with path.open('rb') as f:
            for pos in sample:
                f.seek(44*pos)
                lines.append(' '.join(map(str,struct.unpack('>11I',f.read(44)))))
        start=time.monotonic()
        response=subprocess.check_output([str(native),str(n),'compare'],input='\n'.join(lines)+'\n',text=True)
        elapsed=time.monotonic()-start
        rows=[list(map(int,line.split())) for line in response.splitlines()]
        assert len(rows)==len(sample) and all(len(r)==5 and 0<r[2]<=r[1]<=2047 and 0<=r[4]<=r[3] for r in rows)
        totals=[sum(r[i] for r in rows) for i in range(1,5)]
        data[n]=dict(length=n,parents=len(sample),physical_sha256=sha(path),sample_indices=sample,
            weight_four_subgroup_orbits=totals[0],full_group_orbits=totals[1],
            selected_subgroup_normals=totals[2],selected_full_group_normals=totals[3],elapsed_seconds=elapsed)
        print(n,len(sample),totals,elapsed,flush=True)
    proof=dict(status='PASS',sampled_only=True,levels=data,original_build_recipe_sha256=sha(recipe),new_binary_sha256=sha(native),
               source_sha256=sha(source),driver_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(proof,indent=2)+'\n')


if __name__=='__main__':
    main()
