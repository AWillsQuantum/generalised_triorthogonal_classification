"""Run the length-30 hyperplane scan directly against an independently checked compact cohort."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from scan_restrictions import sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--workers", type=int, required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    output = args.output.resolve()
    plan = json.loads((package / "plan.json").read_bytes())
    assert __debug__ and package.name == "ten-compact-" + sha(package / "plan.json")[:16]
    for name, digest in plan["sources"].items():
        assert sha(package / name) == digest
    union = Path(plan["compact"])
    assert sha(union / "manifest.json") == plan["manifest_sha256"]
    meta = json.loads((union / "manifest.json").read_bytes())
    assert meta["schema"] == "d2-distributed-compact-union-v1"
    identity = meta["identity"]
    assert identity["representative_rule"] == "canonical-full-rref-drop-leading-row-unit-v1"
    assert identity["record_bytes"] == 72
    domain = identity["original"]["domain"]
    assert (domain["n"], domain["k"], domain["check_rows"]) == (30, 11, [2**30-1])
    assert sha(union / "independent.json") == meta["independent_sha256"]
    check = json.loads((union / "independent.json").read_bytes())
    assert check["physical_checked"] and check["status"] == "PASS" and check["unique"] == meta["unique"]
    target = json.loads((package / "targets.json").read_bytes())
    assert sha(package / "targets.bin") == target["targets_sha256"]
    assert len(os.sched_getaffinity(0)) >= args.workers >= 1
    output.mkdir(exist_ok=True, parents=True)
    with (output / "recipe.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prepared = output / "prepared"
        prepared.mkdir(exist_ok=True)
        for name in plan["sources"]:
            link = prepared / name
            if not link.exists():
                link.symlink_to(package / name)
            assert link.resolve() == package / name
        source = prepared / "parents-u32be.bin"
        receipt = prepared / "projection.json"
        if not receipt.exists():
            digest = hashlib.sha256()
            write_digest = hashlib.sha256()
            total = 0
            tmp = source.with_suffix(".tmp")
            previous = b""
            with (union / "union.bin").open("rb") as raw, tmp.open("wb") as out:
                while chunk := raw.read(72*32768):
                    assert len(chunk) % 72 == 0
                    digest.update(chunk)
                    rows = bytearray()
                    for offset in range(0, len(chunk), 72):
                        key = chunk[offset:offset+56]
                        assert key > previous
                        previous = key
                        rows.extend(key[12:56])
                    out.write(rows)
                    write_digest.update(rows)
                    total += len(rows) // 44
            assert digest.hexdigest() == meta["union_sha256"] and total == meta["unique"]
            tmp.replace(source)
            rec = dict(parents=total, source_sha256=digest.hexdigest(), physical_sha256=write_digest.hexdigest(),
                       compact_manifest_sha256=plan["manifest_sha256"])
            tmp = receipt.with_suffix(".tmp")
            tmp.write_text(json.dumps(rec, sort_keys=True) + "\n")
            tmp.replace(receipt)
        projection = json.loads(receipt.read_bytes())
        assert projection["parents"] == meta["unique"] and projection["source_sha256"] == meta["union_sha256"]
        assert projection["compact_manifest_sha256"] == plan["manifest_sha256"]
        assert sha(source) == projection["physical_sha256"]
        files = dict(plan["sources"])
        files["parents-u32be.bin"] = projection["physical_sha256"]
        spec = dict(site="perlmutter", n=30, parents=meta["unique"], first=0, end=meta["unique"], block=16384,
                    scope=meta["coverage"], four_word_selection=True, parent_normal_orbits=True,
                    save_all_hashes=False, bounds_sha256=target["bounds_sha256"], files=files,
                    compact_manifest_sha256=plan["manifest_sha256"], input_plan_sha256=sha(package / "plan.json"))
        manifest = prepared / "manifest.json"
        blob = (json.dumps(spec, sort_keys=True) + "\n").encode()
        if manifest.exists():
            assert manifest.read_bytes() == blob
        else:
            temp = manifest.with_suffix(".tmp")
            temp.write_bytes(blob)
            temp.replace(manifest)
        subprocess.run([sys.executable, "-B", str(package / "scan_restrictions.py"), str(prepared),
                        str(output / "scan"), "--workers", str(args.workers)], check=True)


if __name__ == "__main__":
    main()
