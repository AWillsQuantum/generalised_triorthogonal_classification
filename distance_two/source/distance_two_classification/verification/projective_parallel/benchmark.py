"""Compare the frozen sequential verifier and ordered physical replay on real length-30 records."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from build import checker, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERIAL = HERE.parent / "projective_distributed/build-final/audit"
WORKER = HERE / "build/audit"
SOURCE = ROOT / "data/unit30-q11-compact-pm62920946/union.bin"
WIDTH = 72


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=524288)
    args = parser.parse_args()
    assert args.count > 8193
    build = checker(WORKER, sha(WORKER.with_suffix(".build.json")))
    assert sha(SERIAL) == json.loads(SERIAL.with_suffix(".build.json").read_bytes())["binary_sha256"]
    report = {"status": "PASS", "parallel_build": build, "serial_binary": sha(SERIAL),
              "script_sha256": sha(Path(__file__)), "input": str(SOURCE.relative_to(ROOT)), "cases": []}
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        scratch = Path(name)
        with SOURCE.open("rb") as src:
            source = src.read(args.count * WIDTH)
        assert len(source) == args.count * WIDTH
        for records in (0, 8191, 8192, 8193, args.count):
            body = source[:records * WIDTH]
            primary = scratch / "claimed.bin"
            overlap = scratch / "overlap.bin"
            primary.write_bytes(body)
            overlap.write_bytes(b"".join(body[i:i+WIDTH] for i in range(0,len(body),7*WIDTH)))
            observation = {"records": records, "input_sha256": sha(primary), "overlap_sha256": sha(overlap),
                           "runs": []}
            expected = None
            for worker, threads in [(SERIAL,1), (WORKER,1), (WORKER,2), (WORKER,4), (WORKER,8)]:
                rankfile = scratch / "ranks.bin"
                command = [str(worker),"30","11",str(primary),str(primary),str(overlap),
                           "--physical","--ranks",str(rankfile)]
                start = time.monotonic()
                result = subprocess.run(command,text=True,capture_output=True,check=True,
                                        env={**os.environ,"D2_AUDIT_THREADS":str(threads)})
                wall = time.monotonic()-start
                measured = json.loads(result.stdout)
                ranks = rankfile.read_bytes()
                rankfile.unlink()
                assert measured["unique"] == records and measured["occurrences"] == records+(records+6)//7
                assert len(ranks) == records
                value = measured, hashlib.sha256(ranks).hexdigest()
                if expected is None:
                    expected = value
                assert value == expected
                observation["runs"].append(dict(worker=worker.parent.name,threads=threads,wall_seconds=wall))
            observation.update(result=expected[0], ranks_sha256=expected[1])
            report["cases"].append(observation)

        # Invalid physical matrix in the last block after earlier good blocks have already finished.
        final = bytearray(source)
        final[-17] ^= 1  # Last logical row; require a physical failure even for a coherent source and claim.
        primary.write_bytes(final)
        bad = [str(WORKER),"30","11",str(primary),str(primary),"--physical","--ranks",str(rankfile)]
        outcome = subprocess.run(bad,text=True,capture_output=True,env={**os.environ,"D2_AUDIT_THREADS":"8"})
        original = subprocess.run([str(SERIAL),*bad[1:]],text=True,capture_output=True)
        assert outcome.returncode and original.returncode and not rankfile.exists()
        assert outcome.stderr == original.stderr == "Unit absent from full space\n", outcome.stderr
        report["late_physical_error"] = outcome.stderr.strip()
        primary.write_bytes(source[:WIDTH])
        outcome = subprocess.run(bad,text=True,capture_output=True,
                                 env={**os.environ,"D2_AUDIT_THREADS":"8","SLURM_CPUS_PER_TASK":"4"})
        assert outcome.returncode and not rankfile.exists() and "allocated task CPUs" in outcome.stderr
        report["over_allocation"] = outcome.stderr.strip()
    args.output.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report["cases"][-1]["runs"]),flush=True)


if __name__ == "__main__":
    main()
