"""Bind every unbounded q14 candidate to its physical rows and complete invariant descriptor."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from normalize import RECORD, coefficients, packed, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "inputs", "normalized", "destination"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    assert __debug__ and args.workers > 0
    snapshot = sha(args.package / "manifest.json")
    meta = json.loads((args.package / "manifest.json").read_bytes())
    assert args.package.name == "unit32-norm14-" + snapshot[:16]
    assert sha(args.inputs / "inputs.json") == meta["input_sha256"]
    specs = json.loads((args.inputs / "inputs.json").read_bytes())["parts"]
    engine = Path(__file__).resolve().parents[1] / "intrinsic_normalization/descriptor"
    build = json.loads(engine.with_suffix(".build.json").read_bytes())
    for name, digest in build["hashes"].items():
        assert sha(engine.parent / name) == digest
    output = args.destination
    output.mkdir(exist_ok=True, parents=True)
    absent = []
    jobs = []
    receipts = {}
    for name, spec in sorted(specs.items()):
        path = args.normalized / (name + ".receipt.json")
        if not path.exists():
            absent.append(name)
            continue
        receipt = json.loads(path.read_bytes())
        binding = dict(part=name, input_sha256=spec["sha256"], snapshot_sha256=snapshot,
                       worker_sha256=meta["worker_sha256"])
        assert receipt["binding"] == binding and receipt["records"] == spec["records"]
        normalized = args.normalized / (name + ".jsonl")
        assert sha(normalized) == receipt["output_sha256"]
        receipts[name] = sha(path)
        if receipt["bounded"] == spec["records"]:
            continue
        physical = (args.inputs / name).read_bytes()
        import hashlib
        assert hashlib.sha256(physical).hexdigest() == spec["sha256"]
        count = 0
        with normalized.open("rb") as stream:
            for rec, line in zip(RECORD.iter_unpack(physical), stream, strict=True):
                if b'"bounded":false' in line:
                    idx, value = json.loads(line)
                    assert idx == rec[0] and value["q"] == 14 and value["bounded"] is False
                    jobs.append((spec["n"], idx, coefficients(rec[1:])))
                    count += 1
        assert count == spec["records"] - receipt["bounded"]
    def evaluate(job):
        n, idx, words = job
        name = f"n{n}-{idx:07d}.json"
        path = output / name
        identity = dict(n=n, index=idx, words=words, binary_sha256=build["hashes"]["descriptor"])
        if path.exists():
            result = json.loads(path.read_bytes())
            assert result["identity"] == identity
        else:
            payload = " ".join(map(str, [14, *words])) + "\n"
            run = subprocess.run([str(engine)], input=payload, text=True, capture_output=True, check=True)
            v = json.loads(run.stdout)
            assert v["q"] == 14 and not v["bounded"] and v["primal_points"] > 1024
            result = dict(identity=identity, invariant=v["descriptor"], primal_points=v["primal_points"])
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(packed(result))
            tmp.replace(path)
        return name, packed(result["invariant"])
    groups = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for name, full in pool.map(evaluate, jobs):
            groups.setdefault(full, []).append(name)
    manifest = dict(scope="Exact descriptor equality partitions the fallback candidates. Repeated descriptors need equivalence testing.",
                    snapshot_sha256=snapshot, receipts=receipts, missing_parts=absent, candidates=len(jobs),
                    distinct_descriptors=len(groups), multiplicities=dict(Counter(map(len, groups.values()))),
                    groups=list(groups.values()))
    tmp = output / "groups.tmp"
    tmp.write_bytes(packed(manifest))
    tmp.replace(output / "groups.json")
    print(len(absent), len(jobs), len(groups), manifest["multiplicities"], flush=True)


if __name__ == "__main__":
    main()
