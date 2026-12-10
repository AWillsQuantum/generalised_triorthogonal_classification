"""Recompute the complete residual restriction scan on the laptop with the original native kernel."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAT = ROOT/"verification/alternating_catalog10"
STAGE = ROOT/"staging/ten-parts-19ef9c79aa82e7b3"
STAGE_PIN = "19ef9c79aa82e7b33a30d4d27dcb0eb6782b3f90b79966a1fc57c0e7de975930"
PARTS = ROOT/"data/restriction30-after-preload-parts"
TARGET = ROOT/"results/alternating10-targets-pm62918485"
OUTPUT = ROOT/"results/restriction30-after-preload-apple-replay"
PHYSICAL_PIN = "4d1e6dee412bf4f3156f0c57a5fb6edaf1bbef13aee2f975ffb873fee71f8809"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, record):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    temp.replace(path)


def prepare(workers):
    assert sha(STAGE/"plan.json") == STAGE_PIN
    original = read(STAGE/"plan.json")
    assert original["site"] == "engaging" and original["lanes"] == [[i] for i in range(26)]
    assert all(sha(STAGE/k) == v for k,v in original["files"].items())
    authority = ROOT/"results/unit30-q11-complete/availability.json"
    assert sha(authority) == PHYSICAL_PIN
    domain = read(authority)
    assert domain["complete_projective_unit_sector"] and domain["projective_orbits"] == 105379031
    part_pin = sha(PARTS/"partition.json")
    assert original["partition_sha256"] == part_pin
    verified = read(PARTS/"independent-partition.json")
    assert verified["status"] == "PASS" and verified["partition_sha256"] == part_pin
    assert (verified["remaining"],verified["excluded"]) == (1518682,103860349)
    # The original outer dispatcher has a site allow-list. Its laptop variant
    # adds one allowed name. All manifest, scan, and completion code is identical.
    dispatch = (STAGE/"scan_partition.py").read_bytes()
    old = b'plan["site"] in {"engaging","perlmutter"}'
    assert dispatch.count(old) == 1
    dispatch = dispatch.replace(old,b'plan["site"] in {"engaging","perlmutter","laptop"}')
    plan = dict(original,site="laptop",workers=workers,dispatch_sha256=hashlib.sha256(dispatch).hexdigest(),
                controller_sha256=sha(Path(__file__)),original_stage_sha256=STAGE_PIN,
                complete_physical_authority_sha256=PHYSICAL_PIN)
    blob = (json.dumps(plan,sort_keys=True)+"\n").encode()
    nickname = "ten-parts-"+hashlib.sha256(blob).hexdigest()[:16]
    stage = ROOT/"staging"/nickname
    if not stage.exists():
        with tempfile.TemporaryDirectory(dir=ROOT/"staging") as temp:
            path = Path(temp)/nickname
            path.mkdir()
            for name in plan["files"]:
                os.link(STAGE/name,path/name)
            (path/"plan.json").write_bytes(blob)
            (path/"dispatch_laptop.py").write_bytes(dispatch)
            path.rename(stage)
    assert (stage/"plan.json").read_bytes() == blob and sha(stage/"dispatch_laptop.py") == plan["dispatch_sha256"]
    return stage


def main(workers):
    stage = prepare(workers)
    results = ROOT/"results/laptop"/stage.name
    results.mkdir(parents=True,exist_ok=True)
    parts = read(PARTS/"partition.json")["parts"]
    elapsed_order = sorted(range(len(parts)),key=lambda i:parts[i]["parents"])
    # Take a short first task and then the largest one to measure the tail.
    order = [elapsed_order[0],elapsed_order[-1],*elapsed_order[1:-1]]
    for i in order:
        complete = results/f"part-{i:05d}/complete.json"
        if not complete.exists():
            subprocess.run([sys.executable,"-B",str(stage/"dispatch_laptop.py"),str(stage),str(PARTS),str(results),str(i)],check=True)
        assert read(complete)["physical_sha256"] == parts[i]["physical_sha256"]
        seals = list(results.glob("part-*/complete.json"))
        write(results/"progress.json",dict(parts=len(seals),parents=sum(read(s)["parents"] for s in seals),
              total=len(parts),plan_sha256=sha(stage/"plan.json"),workers=workers))
    if not (OUTPUT/"search.json").is_file():
        subprocess.run([sys.executable,"-B",str(CAT/"collect_partition.py"),str(PARTS),str(TARGET),str(OUTPUT),
                        "--source",str(stage),str(results)],check=True)
    report = read(OUTPUT/"search.json")
    assert report["complete_partition"] and report["sample"] == 1518682 and report["excluded_parents"] == 103860349
    assert len(report["parts"]) == 26 and report["partition_sha256"] == sha(PARTS/"partition.json")
    print(json.dumps(dict(complete=True,search=str(OUTPUT/"search.json"),sha256=sha(OUTPUT/"search.json"),sample=report["sample"])),flush=True)


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    args = parser.parse_args()
    with (ROOT/"cluster/q10-laptop-residual-replay.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        main(args.workers)
