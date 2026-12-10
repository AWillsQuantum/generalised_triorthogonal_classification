"""Start and independently audit the large nested q11 restriction cohort before the full union arrives."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import time
from finish_ten import CAT, DATA, HERE, RESULTS, ROOT, expect, fetch_residual, read, run, sha
import sys

sys.path.insert(0,str(CAT))
from cluster_transport import transport
from launch import submit

CLUSTER = ROOT/"cluster"
SOURCE = RESULTS/"unit30-q11-preload/source.json"
CANONICAL = DATA/"unit30-q11-preload-compact"
PARTS = DATA/"restriction30-preload-parts"
OLD = DATA/"unit30-q11-compact-pm62920946"
SCANNED = RESULTS/"restriction30-preload-audited"
HOST = "a_wills@orcd-login.mit.edu"
SSH = ["ssh","-S",str(Path.home()/".ssh/engaging-a_wills.sock"),"-o","BatchMode=yes","-o","ProxyCommand=false"]


def remote(*args):
    return transport([*SSH,HOST,shlex.join(list(map(str,args)))],capture=True).strip()


def fetch(source,dest,options=()):
    transport(["rsync","-a",*options,"-e",shlex.join(SSH),HOST+":"+str(source),str(dest)])


def wait_remote(path,job,watch):
    check = "if test -f "+shlex.quote(str(path))+"; then echo y; else echo n; fi"
    while transport([*SSH,HOST,check],capture=True).strip() != "y":
        states = remote("sacct","-XnP","-j",str(job),"-o","State").splitlines()
        if any(s.split()[0] in {"FAILED","CANCELLED","OUT_OF_MEMORY","TIMEOUT","NODE_FAIL"} for s in states if s.strip()):
            raise RuntimeError(f"Preparation job {job} requires recovery before {path}")
        if not watch:
            raise FileNotFoundError(path)
        time.sleep(30)


def execute(watch):
    expect(SOURCE,watch)
    handoff = read(SOURCE)
    cfg = read(CLUSTER/"config.json")["clusters"]["engaging"]
    home,pool = Path(cfg["home"]),Path(cfg["pool"])
    origin,ancestry = Path(handoff["union_dir"]),Path(handoff["ancestry"])
    assert handoff["status"] == "PASS" and handoff["site"] == "engaging"
    assert all(path.is_relative_to(pool) and ".." not in path.parts for path in (origin,ancestry))
    pin = sha(SOURCE)
    remote_parts = pool/"inputs"/("restriction30-preload-"+pin[:16])
    archive = pool/"inputs"/("restriction30-preload-transfer-"+pin[:16])
    code = [CAT/n for n in ("partition_compact.py","audit_partition.py","scan_restrictions.py")]
    code.extend([HERE/"prepare_preload.py",HERE/"preload.sbatch",SOURCE])
    old_sha = sha(OLD/"manifest.json")
    checks = {p.name:sha(p) for p in code}
    checks["old-manifest.sha256"] = hashlib.sha256((old_sha+"\n").encode()).hexdigest()
    body = "".join(f"{v}  {n}\n" for n,v in sorted(checks.items())).encode()
    name = "ten-preload-"+hashlib.sha256(body).hexdigest()[:16]
    stage = ROOT/"staging"/name
    stage.mkdir(exist_ok=True)
    for path in code:
        shutil.copyfile(path,stage/path.name)
    (stage/"old-manifest.sha256").write_text(old_sha+"\n")
    (stage/"SHA256SUMS").write_bytes(body)
    remote_stage = home/"source"/name
    cfg_transfer = read(CLUSTER/"canonical-transfer-release.json")
    reg = CLUSTER/(name+"-job.json")
    if not reg.is_file():
        remote("mkdir","-p",remote_stage)
        transport(["rsync","-az","-e",shlex.join(SSH),str(stage)+"/",HOST+":"+str(remote_stage)+"/"])
        cmd=["sbatch","--parsable","--job-name=d2-10-preload","--chdir="+str(home),
             "--output="+str(home/"logs/d2-10-preload-%j.log"),"-A",cfg["account"],"--qos="+cfg["account"],
             "-p","mit_normal","-N","1","-n","1","-c","2","--mem=4G","-t","45",
             str(remote_stage/"preload.sbatch"),str(home),str(remote_stage),
             str(pool/"inputs/restriction-cohort-pm62920946"),str(remote_parts),str(archive),cfg_transfer["engaging"]]
        job=submit("engaging",name,cmd)
        reg.write_text(json.dumps(dict(job=job,source_sha256=pin,stage=name,parts=str(remote_parts),
                                      archive=str(archive)),indent=2)+"\n")
    registration = read(reg)
    assert registration["source_sha256"] == pin and registration["stage"] == name
    job = registration["job"]

    def launch_and_fetch():
        wait_remote(remote_parts/"admission.sha256",job,watch)
        local = DATA/"restriction30-preload-engaging-metadata"
        local.mkdir(exist_ok=True)
        for name_ in ("partition.json","independent-partition.json","admission.sha256"):
            fetch(remote_parts/name_,local/name_)
        assert (local/"admission.sha256").read_text().strip() == sha(local/"independent-partition.json")
        part = read(local/"partition.json")
        assert part["source"]["union_sha256"] == handoff["files"]["union.bin"]
        assert part["excluded_cohort"]["manifest_sha256"] == old_sha
        args = [local,RESULTS/"alternating10-targets-pm62918485","--site","engaging","--modulus",1,"--residues",0,
                "--parts-per-job",1,"--workers",16,"--parallel-jobs",24,"--minutes",25,"--prepared-parts",remote_parts]
        launch = CAT/"launch_partition.py"
        planned = Path(run(launch,*args,"--prepare-only",capture=True))
        run(launch,*args)
        record = CLUSTER/(planned.name+"-job.json")
        assert read(record)["partition_sha256"] == sha(local/"partition.json")
        result = RESULTS/"engaging"/planned.name
        fetch_residual([(record,planned,result)])
        return planned,result

    def restore_and_partition():
        CANONICAL.mkdir(exist_ok=True)
        for name_ in ("manifest.json","independent.json","ranks.bin","ancestry.json"):
            dest = CANONICAL/name_
            if not dest.is_file():
                fetch(ancestry if name_ == "ancestry.json" else origin/name_,dest,("-z",))
            assert sha(dest) == handoff["files"][name_]
        original = CANONICAL/"union.bin"
        if not original.is_file():
            wait_remote(archive/"manifest.json",job,watch)
            mpin = remote("sha256sum",archive/"manifest.json").split()[0]
            bundle = DATA/"restriction30-preload-transfer"
            bundle.mkdir(exist_ok=True)
            fetch(str(archive)+"/",str(bundle)+"/",("--partial","--exclude=*.lock"))
            assert sha(bundle/"manifest.json") == mpin
            codec = ROOT/"verification/canonical_transfer"
            run(codec/"codec.py","restore",bundle,original,"--manifest-sha256",mpin,
                "--library",codec/"build/shuffle.dylib")
        assert sha(original) == handoff["files"]["union.bin"]
        if not (PARTS/"partition.json").is_file():
            run(CAT/"partition_compact.py",CANONICAL,PARTS,"--covered-cohort",OLD)
        if not (PARTS/"independent-partition.json").is_file():
            run(CAT/"audit_partition.py",CANONICAL,PARTS,"--covered-cohort",OLD)
        assert read(PARTS/"partition.json")["source"]["union_sha256"] == handoff["files"]["union.bin"]

    with ThreadPoolExecutor(max_workers=2) as pool_:
        scan = pool_.submit(launch_and_fetch)
        physical = pool_.submit(restore_and_partition)
        physical.result()
        staged,local = scan.result()
    for fname in ("partition.json","independent-partition.json"):
        assert sha(PARTS/fname) == sha(DATA/"restriction30-preload-engaging-metadata"/fname)
    if not (SCANNED/"search.json").is_file():
        run(CAT/"collect_partition.py",PARTS,RESULTS/"alternating10-targets-pm62918485",SCANNED,"--source",staged,local)
    report = read(SCANNED/"search.json")
    assert report["status"] == "PASS" and report["complete_partition"] and report["partition_sha256"] == sha(PARTS/"partition.json")
    print(json.dumps(dict(complete_scanned_parents=report["sample"],target_hits=report["resolved"])),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true")
    args = parser.parse_args()
    with (CLUSTER/"preload-ten.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        execute(args.watch)
