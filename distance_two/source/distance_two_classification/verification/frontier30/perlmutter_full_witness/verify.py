"""Read-only acceptance of the supplementary full PM ten-row witness replay."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

MANIFEST = "30dad1a439721e42c9acbd94114655dcc7fa629c21210ca6cb2ab57559342710"
CERTIFICATE = "e377634144367dfcc8db2f005772eca548b43e8b87d42fee4e1b6dd2de26c2ec"
STAGE = "q10-physical-replay-30dad1a439721e42"
JOB = "62927499"
COUNT = 3403093
SIZE = 3691560


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("accounting", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    assert __debug__ and not a.output.exists()
    root = a.root.resolve()
    source = root / "staging" / STAGE
    manifest_path = source / "manifest.json"
    assert sha(manifest_path) == MANIFEST
    manifest = read(manifest_path)
    assert all(Path(name).name == name and sha(source / name) == value
               for name, value in manifest.items())
    cert = read(source / "certification.json")
    pos = read(source / "positives.json")
    prior = read(source / "independent.json")
    assert manifest["certification.json"] == CERTIFICATE
    assert sha(root / "results/alternating10-through30/certification.json") == CERTIFICATE
    assert cert["status"] == pos["status"] == prior["status"] == "PASS"
    assert cert["sector_complete_through30"] and cert["distance"] == 2
    assert (cert["intrinsic_k"], cert["N"], cert["w"]) == (10, 11, 11)
    assert cert["maximum_input_length"] == 30 and cert["alternating"]
    assert cert["minimized_costs"] == ["n", "N", "w"]
    assert cert["counts_by_minimum_n"]["30"] == COUNT
    assert prior["physical_matrices"] == prior["catalog_indices_and_hashes"] == pos["records"] == COUNT
    assert prior["positive_receipt_sha256"] == manifest["positives.json"]
    assert prior["audit_sources"]["check_ten.cpp"] == manifest["check_ten.cpp"]
    assert prior["audit_sources"]["invariant.h"] == manifest["invariant.h"]
    prefix = cert["witnesses_and_prior_aliases"] + "/"
    for name in ("positives.json", "independent.json", pos["file"]):
        assert cert["evidence"][prefix + name] == manifest[name]
    assert pos["file_sha256"] == manifest[pos["file"]]
    minima = (source / cert["table"]).read_bytes()
    assert len(minima) == SIZE
    assert {str(k): v for k, v in Counter(minima).items() if k} == cert["counts_by_minimum_n"]
    assert cert["table_sha256"] == manifest[cert["table"]]
    hashes_path = source / "hashes.npy"
    with hashes_path.open("rb") as f:
        assert f.read(8) == b"\x93NUMPY\x01\x00"
        header = ast.literal_eval(f.read(int.from_bytes(f.read(2), "little")).decode("ascii"))
        assert header == {"descr": "<u8", "fortran_order": False, "shape": (SIZE,)}
        hashes = f.read()
    assert len(hashes) == 8 * SIZE
    table = source / pos["file"]
    assert table.stat().st_size == COUNT * 52
    checked = 0
    with table.open("rb") as f:
        for index, minimum in enumerate(minima):
            if minimum != 30:
                continue
            record = f.read(52)
            assert len(record) == 52
            assert struct.unpack_from("<IQ", record) == (index, struct.unpack_from("<Q", hashes, 8 * index)[0])
            checked += 1
        assert not f.read(1) and checked == COUNT
    reg_path = root / "cluster" / (STAGE + "-job.json")
    submission_path = root / "cluster" / ("submission-perlmutter-" + JOB + ".json")
    reg = read(reg_path)
    assert str(reg["job"]) == JOB and reg["stage"] == STAGE
    assert reg["manifest_sha256"] == MANIFEST and reg["sector_certificate_sha256"] == CERTIFICATE
    receipt_path = root / "results/perlmutter" / STAGE / "replay.json"
    receipt_hash = sha(receipt_path)
    receipt = read(receipt_path)
    assert receipt["schema"] == "d2-alternating10-perlmutter-physical-replay-v1"
    assert receipt["status"] == "PASS" and receipt["job_id"] == JOB
    assert receipt["physical_witnesses"] == COUNT and receipt["concurrent_workers"] == 12
    assert receipt["manifest_sha256"] == MANIFEST and receipt["sector_certificate_sha256"] == CERTIFICATE
    assert receipt["source_file_sha256"] == manifest[pos["file"]]
    assert receipt["minima_sha256"] == manifest[cert["table"]]
    assert receipt["compiler"] == "g++ (SUSE Linux) 14.3.0"
    assert receipt["compiled_verifier_sha256"] != prior["compiled_verifier_sha256"]
    accounting = [line.split("|") for line in a.accounting.read_text().splitlines() if line]
    main_job = [row for row in accounting if row[0] == JOB]
    assert len(main_job) == 1 and main_job[0][1:3] == ["COMPLETED", "0:0"]
    assert all(row[1:3] == ["COMPLETED", "0:0"] for row in accounting)
    assert sha(receipt_path) == receipt_hash
    result = {
        "schema": "d2-supplemental-ten-row-pm-replay-acceptance-v1", "status": "PASS",
        "scope": "Supplementary second-compiler physical replay; no alteration or new completeness claim for the classified table.",
        "job_id": JOB, "replacement_submitted": False, "scheduler_mutations": [],
        "physical_witnesses": COUNT, "independently_replayed_catalog_indices": checked,
        "native_seconds": receipt["seconds"], "compiler": receipt["compiler"],
        "native_binary_sha256": receipt["compiled_verifier_sha256"],
        "prior_native_binary_sha256": prior["compiled_verifier_sha256"],
        "trust_boundary": "The pinned frozen native checker and successful Slurm execution certify the repeated physical computations; this verifier independently replays all input bytes, exact catalogue indexing and receipt/source links.",
        "evidence": {str(path.relative_to(root)): sha(path) for path in
                     (manifest_path, receipt_path, reg_path, submission_path, a.accounting.resolve(),
                      a.accounting.resolve().with_name("accounting-origin.json"))},
        "source_sha256": sha(Path(__file__)), "source_manifest": manifest,
        "accounting": accounting,
    }
    with a.output.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"status": "PASS", "physical_witnesses": COUNT, "audit_sha256": sha(a.output)}))


if __name__ == "__main__":
    main()
