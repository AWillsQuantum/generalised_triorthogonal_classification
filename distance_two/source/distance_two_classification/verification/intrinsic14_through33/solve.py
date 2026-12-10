"""Prove equivalences inside the finite residual q14 buckets by explicit invertible maps."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

from normalize import packed,sha
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"unit30_output"))
import algebra


def to_standard(source, target):
    pivots = {}
    for v, image in zip(target, source, strict=True):
        while v and v.bit_length() in pivots:
            y, z = pivots[v.bit_length()]
            v ^= y
            image ^= z
        assert v
        pivots[v.bit_length()] = v, image
    assert len(pivots) == 14
    basis = []
    for i in range(14):
        v, image = 1<<i, 0
        while v:
            y, z = pivots[v.bit_length()]
            v ^= y
            image ^= z
        basis.append(image)
    return basis


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("coarse", "refined", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--seconds", type=int, default=6)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    assert __debug__ and min(a.seconds,a.workers)>0
    native = HERE/"equivalence14"
    build = json.loads(native.with_suffix(".build.json").read_bytes())
    assert sha(native) == build["binary_sha256"]
    for name, pin in build["sources"].items():
        assert sha(HERE.parents[2]/name) == pin
    kernel = json.loads((a.refined/"groups.json").read_bytes())
    assert kernel["coarse_sha256"] == sha(a.coarse/"groups.json")
    assert kernel["independent_new_basis_controls"]
    assert kernel["build_sha256"] == sha(HERE/"kernel14.build.json")
    groups = [sorted(group) for group in kernel["groups"]]
    a.output.mkdir(exist_ok=True, parents=True)
    def solve(pair):
        member, rep = pair
        left_file = a.coarse/member
        right_file = a.coarse/rep
        left = json.loads(left_file.read_bytes())["identity"]["words"]
        right = json.loads(right_file.read_bytes())["identity"]["words"]
        path = a.output/member
        binding = dict(left_sha256=sha(left_file), right_sha256=sha(right_file), executable_sha256=sha(native))
        new = True
        if path.exists():
            r = json.loads(path.read_bytes())
            assert r["binding"] == binding
            new = r["basis"] is None and r["seconds"] < a.seconds
        if new:
            if left == right:
                basis = [1<<i for i in range(14)]
                v = dict(found=True, method="identical physical tensor coefficients")
            else:
                data = "".join(" ".join(map(str,[14,*words]))+"\n" for words in (left,right))
                proc = subprocess.run([str(native),str(a.seconds)],input=data,text=True,check=True,capture_output=True,
                                      timeout=a.seconds+120)
                v = json.loads(proc.stdout)
                basis = to_standard(v["source_basis"],v["target_basis"]) if v["found"] else None
            r = dict(binding=binding, representative=rep, seconds=a.seconds, basis=basis, search=v)
            if basis is not None:
                assert algebra.image(14,left,basis) == right
            temp = path.with_suffix(".tmp")
            temp.write_bytes(packed(r))
            temp.replace(path)
        if r["basis"] is not None:
            assert algebra.image(14,left,r["basis"]) == right
        return member,r["basis"] is not None
    pairs = [(member,g[0]) for g in groups for member in g[1:]]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        solved = dict(pool.map(solve,pairs))
    unresolved = [m for m,ok in solved.items() if not ok]
    result = dict(status="PASS" if not unresolved else "PARTIAL",refined_sha256=sha(a.refined/"groups.json"),
                  total_members=sum(map(len,groups)),distinct_descriptors=len(groups),proven_pairs=sum(solved.values()),
                  unresolved=unresolved,groups=groups,source_sha256=sha(Path(__file__)),
                  search_build_sha256=sha(native.with_suffix(".build.json")),
                  pair_file_sha256={m:sha(a.output/m) for m in solved})
    (a.output/"equivalence.json").write_bytes(packed(result))
    print(result["status"], result["proven_pairs"], len(unresolved), flush=True)


if __name__ == "__main__":
    main()
