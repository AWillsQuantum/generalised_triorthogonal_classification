"""Run the remaining intrinsic-ten restriction scans and publish the certified table."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAT = ROOT / "verification/alternating_catalog10"
RESULTS = ROOT / "results"
DATA = ROOT / "data"
BATCH_HARVEST_SHA256 = "95771ab3560448a75b899097d4e7c04e898f94efb291f9ec73ff6c03f94b7331"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def run(script, *args, capture=False):
    command = [sys.executable, "-B", str(script), *map(str, args)]
    result = subprocess.run(command, cwd=ROOT, check=True, capture_output=capture, text=True)
    return result.stdout.strip() if capture else None


def expect(path, watch):
    while not path.is_file():
        if not watch:
            raise FileNotFoundError(path)
        time.sleep(45)


def fetch_residual(jobs, legacy_transport=False):
    registrations = [job[0] for job in jobs]
    if legacy_transport:
        run(CAT / "fetch_partition.py", *registrations, "--watch")
    else:
        fetcher = CAT / "fetch_partition_batches.py"
        assert sha(fetcher) == BATCH_HARVEST_SHA256, "Reviewed batch fetcher changed"
        run(fetcher, *registrations, "--registration-sha256",
            *(sha(path) for path in registrations), "--watch", "--workers", 2, "--batch-parts", 4)


def execute(watch, legacy_transport=False):
    full = RESULTS / "unit30-q11-complete"
    ready = full / "availability.json"
    expect(ready, watch)
    receipt = read(ready)
    assert receipt["status"] == "PASS"
    for name in ("compact/manifest.json", "compact/independent.json", "compact/union.bin",
                 "compact/ranks.bin", "ancestry-audit.json"):
        assert sha(full / name) == receipt["files"][name]
    ancestry = full / "ancestry-audit.json"
    audit = read(ancestry)
    assert audit["status"] == "PASS" and audit["complete_projective_unit_sector"]
    assert (audit["n"], audit["k"]) == (30, 11) and audit["range_ids"] == list(range(7529))
    assert audit["union_manifest_sha256"] == receipt["files"]["compact/manifest.json"]
    assert audit["union_sha256"] == receipt["files"]["compact/union.bin"]
    assert audit["parent_audit_sha256"] == sha(ROOT / "verification/projective_stream/n30-q12-audit.json")

    partial = DATA / "unit30-q11-compact-pm62920946"
    parts = DATA / "restriction30-final-parts"
    old_parts = DATA / "restriction30-pm62920946-parts"
    target = RESULTS / "alternating10-targets-pm62918485"
    bounds = RESULTS / "alternating10-bounds-pm62918485"
    scanned = RESULTS / "restriction30-final-residual-audited"
    old_scan = RESULTS / "restriction30-pm62920946-audited"
    if not (parts / "partition.json").is_file():
        run(CAT / "partition_compact.py", full / "compact", parts, "--covered-cohort", partial)
    if not (parts / "independent-partition.json").is_file():
        run(CAT / "audit_partition.py", full / "compact", parts, "--covered-cohort", partial)
    part = read(parts / "partition.json")
    assert part["source"]["union_sha256"] == audit["union_sha256"]
    assert part["excluded_cohort"] == read(old_parts / "partition.json")["source"]

    def launch(site):
        resources = (["--residues", 0, 1, "--parts-per-job", 1, "--workers", 16, "--parallel-jobs", 20, "--minutes", 40]
                     if site == "engaging" else
                     ["--residues", 2, "--parts-per-job", 3, "--workers", 128, "--parallel-jobs", 8, "--minutes", 30])
        args = [parts, target, "--site", site, "--modulus", 3, *resources]
        script = CAT / "launch_partition.py"
        stage = Path(run(script, *args, "--prepare-only", capture=True))
        run(script, *args)
        registration = ROOT / "cluster" / (stage.name + "-job.json")
        assert read(registration)["partition_sha256"] == sha(parts / "partition.json")
        return registration, stage, RESULTS / site / stage.name

    if not (scanned / "search.json").is_file():
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = list(pool.map(launch, ("engaging", "perlmutter")))
        selected = [i for receipt, _, _ in jobs for i in read(receipt)["parts"]]
        assert sorted(selected) == [i for i, row in enumerate(part["parts"]) if row["parents"]]
        fetch_residual(jobs, legacy_transport)
        sources = [arg for _, stage, dest in jobs for arg in ("--source", stage, dest)]
        run(CAT / "collect_partition.py", parts, target, scanned, *sources)
    expect(old_scan / "search.json", watch)
    reports = [read(d / "search.json") for d in (old_scan, scanned)]
    for report in reports:
        assert report["status"] == "PASS" and report["complete_partition"]
        assert report["target_sha256"] == sha(target / "targets.bin")
    if any(r["resolved"] for r in reports):
        refined = RESULTS / "alternating10-bounds-full30-restrictions"
        if not (refined / "bounds.json").is_file():
            with tempfile.TemporaryDirectory(dir=RESULTS) as tmp:
                candidate = Path(tmp) / "refined"
                run(CAT / "refine_supports.py", bounds, candidate, "--physical", old_scan, "--physical", scanned)
                candidate.rename(refined)
    else:
        refined = bounds
    witnesses = RESULTS / "alternating10-length30-positives"
    run(HERE / "export_ten.py", refined, witnesses)
    if not (witnesses / "independent.json").is_file():
        run(HERE / "check_ten.py", witnesses)
    sector = RESULTS / "alternating10-through30"
    if not (sector / "certification.json").is_file():
        run(HERE / "seal_ten.py", ancestry, parts, scanned, target, bounds, witnesses, sector,
            "--cohort-partition", old_parts, "--cohort-scan", old_scan)
    run(HERE / "ten_table.py", "table", sector, witnesses, sector / "frontier.csv.gz")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Wait for the complete native source and running cohort.")
    parser.add_argument("--legacy-fetch", action="store_true", help="Use the original whole-job rsync transport for final residual scans.")
    options = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    with (ROOT / "cluster" / "finish-ten.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(options.watch, options.legacy_fetch)
