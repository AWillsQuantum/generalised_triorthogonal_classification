"""Record or exhaustively replay a native reverse NO decision."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


FIELDS = ("algorithm", "status", "n", "N", "k", "threshold", "visited_states",
          "hyperplanes_examined", "trace64")


def matrix_hash(rows, k):
    data = json.dumps([k, rows], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def run(binary, rows, k, threshold, states, edges, seconds):
    args = [str(binary), "--outputs", str(k), "--threshold", str(threshold),
            "--max-states", str(states), "--max-hyperplanes", str(edges),
            "--seconds", str(seconds)]
    output = subprocess.run(args, input="\n".join(rows) + "\n", text=True,
                            check=True, capture_output=True)
    return json.loads(output.stdout)


def receipt(rows, response):
    if response["status"] != "NO" or response["algorithm"] != "reverse-flats-v1":
        raise ValueError("recording requires a completed reverse-flats-v1 NO")
    return {"schema": "gt-reverse-no-v1", "generator_matrix_rows": rows,
            "matrix_sha256": matrix_hash(rows, response["k"]),
            "decision": {name: response[name] for name in FIELDS}}


def replay(binary, record):
    rows = record["generator_matrix_rows"]
    expected = record["decision"]
    if (record["schema"] != "gt-reverse-no-v1" or expected["algorithm"] != "reverse-flats-v1"
            or expected["status"] != "NO" or matrix_hash(rows, expected["k"]) != record["matrix_sha256"]):
        raise ValueError("invalid negative receipt or incorrect matrix digest")
    actual = run(binary, rows, expected["k"], expected["threshold"],
                 max(1, expected["visited_states"]), max(1, expected["hyperplanes_examined"]), 0)
    if {name: actual.get(name) for name in FIELDS} != expected:
        raise ValueError("exhaustive rerun disagrees with the receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    record = modes.add_parser("record", help="read a binary matrix from standard input")
    record.add_argument("binary", type=Path)
    record.add_argument("--outputs", required=True, type=int)
    record.add_argument("--threshold", required=True, type=int)
    record.add_argument("--max-states", type=int, default=1000000)
    record.add_argument("--max-hyperplanes", type=int, default=10000000)
    record.add_argument("--seconds", type=float, default=0)
    verify = modes.add_parser("verify", help="repeat the exact finite negative decision")
    verify.add_argument("binary", type=Path)
    verify.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.mode == "record":
        rows = [s for s in sys.stdin.read().splitlines() if s]
        result = run(args.binary.resolve(), rows, args.outputs, args.threshold,
                     args.max_states, args.max_hyperplanes, args.seconds)
        if result["status"] != "NO":
            print(f"No negative receipt. Solver returned {result['status']}.", file=sys.stderr)
            return 1
        print(json.dumps(receipt(rows, result), indent=2))
    else:
        replay(args.binary.resolve(), json.loads(args.receipt.read_text()))
        print("Verified exhaustive NO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
