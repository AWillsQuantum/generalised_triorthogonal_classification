"""Measure the reviewed normalizer on stratified physical length-32, k=14 candidates."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "verification/unit30_output"))
from stream_batch import algebra, encode, quotient, sha, words


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ranges", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    worker = ROOT / "verification/intrinsic_normalization/normalize"
    review = json.loads((worker.parent / "independent-audit.json").read_bytes())
    assert __debug__ and review["status"] == "PASS" and review["binary_sha256"] == sha(worker)
    reports = list(args.ranges.glob("*pilot6-*.json"))
    assert len(reports) == 1
    report = json.loads(reports[0].read_bytes())
    inputs = []
    for entry in report["ranges"]:
        path = args.ranges / "q14-parts" / f"{entry['start']:09d}-{entry['count']:05d}.jsonl"
        assert sha(path) == entry["output_sha256"]
        rows = path.read_bytes().splitlines()[:-1]
        for idx in sorted({i * (len(rows)-1) // 15 for i in range(16)}):
            record = json.loads(rows[idx])
            assert record["kind"] == "projective_orbit"
            physical = record["logical_rows"]
            reduced, _ = quotient(physical)
            if len(reduced) == 14:
                inputs.append(dict(range_id=entry["range_id"], index=idx, logical_rows=physical, words=words(physical)))
    args.output.mkdir()
    (args.output / "inputs.json").write_bytes(encode(inputs))
    times = []
    answers = []
    for rec in inputs:
        payload = " ".join(map(str, [14, *rec["words"]])) + "\n"
        started = time.monotonic()
        result = subprocess.run([str(worker)], input=payload, capture_output=True, check=True, text=True, timeout=90)
        times.append(time.monotonic() - started)
        answer = json.loads(result.stdout)
        assert answer["q"] == 14
        if answer["bounded"]:
            assert algebra.image(14, rec["words"], answer["basis"]) == answer["words"]
        answers.append(answer)
    (args.output / "answers.json").write_bytes(encode(answers))
    receipt = dict(status="PASS", scope="Stratified physical sample only", records=len(inputs),
                   bounded=sum(a["bounded"] for a in answers), native_seconds=sum(times),
                   maximum_native_seconds=max(times), range_report_sha256=sha(reports[0]),
                   inputs_sha256=sha(args.output / "inputs.json"), answers_sha256=sha(args.output / "answers.json"),
                   normalizer_sha256=sha(worker), source_sha256=sha(Path(__file__)))
    (args.output / "audit.json").write_bytes(encode(receipt))
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
