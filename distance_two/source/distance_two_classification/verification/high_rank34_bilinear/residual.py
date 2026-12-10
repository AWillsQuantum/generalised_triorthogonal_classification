"""Enumerate surviving rank-eight length-34 projective tasks with the reviewed wide worker."""
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations_with_replacement
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT/"analysis"))
from propose_logical_pruning import analyse, nullspace, reasons


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(p, v):
    p.write_text(json.dumps(v, sort_keys=True, separators=(",", ":")) + "\n")


def build():
    base = ROOT/"baseline/projective_wide/build-local"
    parent = base/"raw-projective-wide.build.json"
    assert sha(parent) == "89becdcf9a15be857afc94572be9ea30bbe94a75ca366393276328275cfbb7c0"
    config = json.loads(parent.read_bytes())
    assert sha(base/"raw-projective-wide") == config["binary_sha256"]
    for n, digest in config["inputs"]["sources"].items():
        assert sha(base/n) == digest
    dest = HERE/"build"
    dest.mkdir(exist_ok=True)
    raw = (base/"raw.cpp").read_text()
    guard = "n > 33"
    assert raw.count(guard) == 1
    (dest/"raw.cpp").write_text(raw.replace(guard, "(n > 34 || (n == 34 && (argc != 11 || maximum_q > 9)))"))
    cmd = config["inputs"]["command"].copy()
    cmd[cmd.index(str(base/"raw.cpp"))] = str(dest/"raw.cpp")
    cmd.insert(1, "-I" + str(base))
    worker = dest/"raw34"
    cmd[-1] = str(worker)
    subprocess.run(cmd, check=True)
    dependencies = {arg:sha(Path(arg)) for arg in cmd if Path(arg).suffix in {".o", ".a", ".dylib"}}
    dump(dest/"build.json", dict(binary_sha256=sha(worker), parent_sha256=sha(parent), source_sha256=sha(dest/"raw.cpp"),
                                 driver_sha256=sha(Path(__file__)), linked_artifacts=dependencies, command=cmd))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["build", "enumerate"])
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    assert __debug__
    if args.phase == "build":
        build()
        return
    worker = HERE/"build/raw34"
    receipt = HERE/"build/build.json"
    assert sha(worker) == json.loads(receipt.read_bytes())["binary_sha256"]
    target = ROOT/"results/high-rank34-bilinear"
    raw = target/"residual-native"
    raw.mkdir(exist_ok=True)
    checks = json.loads((target/"unresolved-checks.json").read_bytes())
    assert len(checks) == 208
    inputs = []
    for rec in checks:
        h = rec["check_rows"]
        props = analyse(dict(n=34, check_rows=h))
        q = props["quotient_dimension"]
        assert q == rec["quotient_dimension"]
        ks = [k for k in range(1, 10) if not reasons(dict(k=k), props)]
        if props["collision"]:
            i, j = props["collision"]["positions"]
            v = nullspace([a&b for a,b in combinations_with_replacement(h,2)],34)
            assert i != j and all(((x>>i)^(x>>j))&1 == 0 for x in h+v)
            assert not ks
        inputs.append(dict(**rec, analysis=props, retained=ks))
    dump(target/"residual-domain.json", inputs)
    def solve(rec):
        ks = rec["retained"]
        if not ks: return
        idx, h = rec["index"], rec["check_rows"]
        path = raw/f"h{idx:08d}.jsonl"
        info = path.with_suffix(".receipt.json")
        if info.exists():
            old=json.loads(info.read_bytes())
            assert old["output_sha256"] == sha(path) and old["build_sha256"] == sha(receipt) and old["check"] == rec
            return
        tmp = path.with_suffix(".writing")
        with tmp.open("wb") as f:
            subprocess.run([str(worker), "34", str(max(ks)), *map(str,h)], stdout=f, check=True, timeout=2400,
                           env=dict(os.environ, D2_PREFIX_THREADS="1"))
        levels = []; count = weight = 0
        for line in tmp.open("rb"):
            row=json.loads(line); k=len(levels)+1
            assert (row["n"],row["r"],row["k"]) == (34,8,k)
            if row["kind"] == "raw_candidate":
                assert row["check_rows"] == h and row["d_Z"] == 2 and k in ks
                count += 1; weight += row["orbit_size"]
            else:
                assert row["kind"] == "projective_census" and row["mode"] == "orbits"
                assert (row["nonzero_representatives"],row["weighted_nonzero"]) == (count,weight)
                levels.append(count); count=weight=0
        assert len(levels)==max(ks) and not count
        tmp.replace(path)
        dump(info, dict(output_sha256=sha(path), check=rec, build_sha256=sha(receipt), positive_by_k=levels))
        print(idx, levels, flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(solve, inputs))


if __name__ == "__main__":
    main()
