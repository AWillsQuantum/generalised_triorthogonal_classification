"""Estimate the q11 census size from labelled isotropic flags and their exact stabilizers."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
UNIT=(1<<30)-1


def sample(rng):
    pivots=[UNIT]
    axes=[29]
    fixed=1<<29
    rows=[]
    for _ in range(11):
        while True:
            x=rng.getrandbits(30)&~fixed
            for v,b in zip(pivots,axes):
                x|=((v&x).bit_count()&1)<<b
            y=x
            for v,b in zip(pivots,axes):
                if y>>b&1:y^=v
            if y:break
        b=y.bit_length()-1
        pivots=[(v^y if v>>b&1 else v) for v in pivots]+[y]
        axes.append(b);fixed|=1<<b;rows.append(x)
    return rows


def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path);p.add_argument("--draws",type=int,default=16384)
    args=p.parse_args();args.output.mkdir()
    rng=random.Random(1796829523)
    source=ROOT/"baseline/projective_compressed/q11-parent-index.json"
    worker=ROOT/"baseline/projective_descent/build/worker"
    mass=json.loads(source.read_bytes())["expected_child_projective_mass"]
    groups=[]
    packed=args.output/"rows-u32be.bin"
    stabilizers=args.output/"stabilizers.jsonl"
    with packed.open("wb") as raw,stabilizers.open("w") as out:
        def consume(rows):
            lines="".join(" ".join(map(str,x))+"\n" for x in rows)
            proc=subprocess.run([str(worker),"seed","30","11",str(UNIT)],input=lines,text=True,capture_output=True,check=True)
            parsed=list(map(json.loads,proc.stdout.splitlines()));footer=parsed.pop()
            assert footer["input_projective_orbits"]==len(rows)==footer["input_orbits"]
            if len(parsed)<len(rows):
                for x in rows:consume([x])
                return
            for x in parsed:
                aut=x["automorphism_order"]
                assert aut*x["orbit_size"]==math.factorial(30)
                raw.write(struct.pack(">11I",*x["logical_rows"]))
                groups.append(aut);out.write(str(aut)+"\n")
        batch=[]
        for _ in range(args.draws):
            rows=sample(rng)
            if len({sum((w>>j&1)<<i for i,w in enumerate(rows)) for j in range(30)})<30:continue
            batch.append(rows)
            if len(batch)==128:consume(batch);batch.clear()
        if batch:consume(batch)
    scale=mass/math.factorial(30)
    report=dict(scope="Planning estimate only. Uniform labelled projective sampling; stabilizer-weighted orbit count.",
                seed=1796829523,draws=args.draws,projective_samples=len(groups),exact_mass=mass,
                rigorous_lower_bound=(mass+math.factorial(30)-1)//math.factorial(30),stabilizers=Counter(groups),
                estimated_distinct=round(scale*statistics.mean(groups)),
                empirical_standard_error=round(scale*statistics.stdev(groups)/math.sqrt(len(groups))),
                caveat="Rare highly symmetric flags can substantially increase sampling error.",
                input_sha256=sha(source),worker_sha256=sha(worker),source_sha256=sha(Path(__file__)),
                packed_sha256=sha(packed),stabilizers_sha256=sha(stabilizers))
    (args.output/"forecast.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)


if __name__=="__main__":
    main()
