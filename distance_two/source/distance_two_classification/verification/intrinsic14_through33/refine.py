"""Compare complete invariant arrays and independently test the q14 kernel partitions in new bases."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys

from normalize import packed, sha

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"unit30_output"))
import algebra


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("coarse", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    a = parser.parse_args()
    source = a.coarse / "groups.json"
    index = json.loads(source.read_bytes())
    assert not index["missing_parts"]
    build = json.loads((HERE/"kernel14.build.json").read_bytes())
    native = HERE/"kernel14"
    assert sha(native) == build["binary_sha256"]
    for name, pin in build["sources"].items():
        assert sha(HERE.parents[2]/name) == pin
    a.destination.mkdir(exist_ok=True, parents=True)
    def run(words):
        payload = " ".join(map(str, [14, *words])) + "\n"
        proc = subprocess.run([str(native)], input=payload, capture_output=True, check=True, text=True)
        return json.loads(proc.stdout)
    def evaluate(name):
        record = json.loads((a.coarse/name).read_bytes())
        words = record["identity"]["words"]
        path = a.destination/name
        identity = dict(source_sha256=sha(a.coarse/name), worker_sha256=sha(native))
        if path.exists():
            result = json.loads(path.read_bytes())
            assert result["identity"] == identity
        else:
            result = dict(identity=identity, descriptor=run(words))
            temp = path.with_suffix(".tmp")
            temp.write_bytes(packed(result))
            temp.replace(path)
        return name, packed(result["descriptor"])
    repeated = [name for group in index["groups"] if len(group)>1 for name in group]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        arrays = dict(pool.map(evaluate, repeated))
    groups = []
    for coarse in index["groups"]:
        subgroups = defaultdict(list)
        for name in coarse:
            subgroups[arrays.get(name, b"")].append(name)
        groups.extend(subgroups.values())
    rng = random.Random(774331)
    probes = []
    for name in rng.sample(repeated, min(16, len(repeated))):
        value = json.loads((a.coarse/name).read_bytes())
        words = algebra.image(14, value["identity"]["words"], algebra.changed(14,rng))
        assert packed(run(words)) == arrays[name]
        probes.append(name)
    assert sorted(x for g in groups for x in g) == sorted(x for g in index["groups"] for x in g)
    result = dict(coarse_sha256=sha(source), source_sha256=sha(Path(__file__)), build_sha256=sha(HERE/"kernel14.build.json"),
                  multiplicities=dict(Counter(map(len,groups))), groups=groups, independent_new_basis_controls=probes,
                  physical_and_prior=index["candidates"], repeated_descriptors_replayed=len(arrays))
    dest = a.destination/"groups.json"
    dest.write_bytes(packed(result))
    print(len(groups), result["multiplicities"], flush=True)


if __name__ == "__main__":
    main()
