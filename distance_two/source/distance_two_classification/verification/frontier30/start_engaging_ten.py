"""Start the residual Engaging scan on its producing cluster while the canonical union is replicated."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import sys
import time

from finish_ten import CAT, DATA, HERE, RESULTS, ROOT, expect, read, run, sha
sys.path.insert(0, str(CAT))
from cluster_transport import transport
from launch import submit


def main(args):
    cfg = read(ROOT / "cluster/config.json")["clusters"]["engaging"]
    home, pool = cfg["home"], cfg["pool"]
    full = pool + "/results/unit30-q11-complete"
    cohort = pool + "/inputs/restriction-cohort-pm62920946"
    parts = pool + "/inputs/restriction30-final-engaging"
    subset_manifest = sha(DATA / "unit30-q11-compact-pm62920946/manifest.json")
    metadata = DATA / "restriction30-final-engaging-metadata"
    raw_per_part = 524288
    resources = ["--modulus",3,"--residues",0,1,"--parts-per-job",1,"--workers",16,"--parallel-jobs",20,"--minutes",40]
    if args.preload:
        source = RESULTS/"unit30-q11-preload/source.json"
        expect(source,args.watch)
        authority = read(source)
        assert authority["status"] == "PASS" and authority["site"] == "engaging"
        cohort = authority["union_dir"]
        assert Path(cohort).is_relative_to(Path(pool)) and ".." not in Path(cohort).parts
        subset_manifest = authority["files"]["manifest.json"]
        parts = pool + "/inputs/restriction30-after-preload"
        metadata = DATA/"restriction30-after-preload-engaging-metadata"
        raw_per_part = 4194304
        resources = ["--modulus",1,"--residues",0,"--parts-per-job",1,"--workers",16,"--parallel-jobs",16,"--minutes",35]
    host = "a_wills@orcd-login.mit.edu"
    ssh = ["ssh", "-S", str(Path.home() / ".ssh/engaging-a_wills.sock"), "-o", "BatchMode=yes",
           "-o", "ProxyCommand=false"]
    files = [CAT / n for n in ("partition_compact.py", "audit_partition.py", "scan_restrictions.py")]
    files.append(HERE / "prepare_parts.sbatch")
    sums = "".join(f"{sha(p)}  {p.name}\n" for p in files).encode()
    name = "prepare-ten-" + hashlib.sha256(sums).hexdigest()[:16]
    stage = ROOT / "staging" / name
    stage.mkdir(exist_ok=True)
    for p in files:
        shutil.copyfile(p, stage / p.name)
    (stage / "SHA256SUMS").write_bytes(sums)
    remote = home + "/source/" + name
    transport([*ssh, host, shlex.join(["mkdir", "-p", remote])])
    transport(["rsync", "-az", "-e", shlex.join(ssh), str(stage) + "/", host + ":" + remote + "/"])
    reg = ROOT / "cluster" / (name + ("-nested" if args.preload else "") + "-job.json")

    def exists(path):
        return transport([*ssh, host, "if test -f " + shlex.quote(path) +
                          "; then echo yes; else echo no; fi"], capture=True).strip() == "yes"

    if not reg.is_file():
        while not (exists(full + "/availability.json") and exists(cohort + "/union.bin")):
            if not args.watch:
                raise FileNotFoundError("Awaiting the remote complete q11 census and the registered cohort")
            time.sleep(45)
        command = ["sbatch", "--parsable", "--job-name=d2-10-project", "--chdir=" + home,
                   "--output=" + home + "/logs/d2-10-project-%j.log", "-A", cfg["account"],
                   "--qos=" + cfg["account"], "-p", "mit_normal", "-N", "1", "-n", "1", "-c", "1",
                   "--mem=4G", "-t", "45", remote + "/prepare_parts.sbatch", home, remote, full,
                   cohort, parts, subset_manifest, str(raw_per_part)]
        job = submit("engaging", name, command)
        reg.write_text(json.dumps(dict(job=job, parts=parts, source=name), indent=2) + "\n")
    job = read(reg)["job"]
    while not exists(parts + "/independent-partition.json"):
        states = transport([*ssh, host, shlex.join(["sacct", "-XnP", "-j", str(job), "-o", "State"])],
                           capture=True).splitlines()
        if any(s.split()[0] in {"FAILED","TIMEOUT","CANCELLED","OUT_OF_MEMORY","NODE_FAIL"} for s in states if s.strip()):
            raise RuntimeError(f"Engaging partition preparation job {job} requires recovery")
        if not args.watch:
            raise RuntimeError(f"Waiting for Engaging partition preparation job {job}")
        time.sleep(45)
    metadata.mkdir(exist_ok=True)
    for f in ("partition.json", "independent-partition.json"):
        transport(["rsync", "-az", "-e", shlex.join(ssh), host + ":" + parts + "/" + f, str(metadata / f)])
    inventory = read(metadata / "partition.json")
    assert inventory["source"]["range_ids"] == list(range(7529))
    assert inventory["excluded_cohort"]["manifest_sha256"] == subset_manifest
    assert read(metadata / "independent-partition.json")["partition_sha256"] == sha(metadata / "partition.json")
    if inventory["parents_in_parts"]:
        run(CAT / "launch_partition.py", metadata, RESULTS / "alternating10-targets-pm62918485",
            "--site", "engaging", *resources, "--prepared-parts", parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--preload",action="store_true",help="Subtract the larger independently checked partial union.")
    args = parser.parse_args()
    with (ROOT / ("cluster/prepare-ten-nested.lock" if args.preload else "cluster/prepare-ten-engaging.lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main(args)
