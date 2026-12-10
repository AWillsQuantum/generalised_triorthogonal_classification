"""Independently replay candidate validity and forward-search width optimality."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "code/code"))
sys.path.insert(0, str(WORKSPACE / "research/verification"))
from protocol_checks import check_matrix, exact_distance_and_coefficient
from width import schedule


def verify(frontier, width_solver):
    records = json.loads(frontier.read_text())
    decisions = []
    for row in records["protocols"]:
        rows, k = row["generator_matrix_rows"], row["k"]
        _, columns = check_matrix(rows, k)
        distance, coefficient = exact_distance_and_coefficient(columns, k)
        assert distance == row["d_Z"] == 2 and coefficient == row["error_coefficient"]
        assert len(rows) == row["N"] and len(rows[0]) == row["n"]
        assert len(set(columns)) == row["n"]
        for bound, expected in [(row["w"] - 1, "NO"), (row["w"], "YES")]:
            result = json.loads(subprocess.check_output(
                [str(width_solver), "--outputs", str(k), "--threshold", str(bound), "--max-states", "5000000"],
                input="\n".join(rows)+"\n", text=True))
            assert result["status"] == expected, (row["output_id"], bound, result)
            if expected == "YES":
                realized = schedule(rows, k, result["order_1based"])
                assert realized["width"] <= bound
            decisions.append(dict(output_id=row["output_id"], n=row["n"], N=row["N"], **result))
    for a, b in itertools.permutations(records["protocols"], 2):
        if a["output_id"] == b["output_id"]:
            assert not all(a[c] <= b[c] for c in ("n", "N", "w")), (a, b)
    return dict(scope="Individual listed witnesses and Pareto consistency", frontier_sha256=hashlib.sha256(frontier.read_bytes()).hexdigest(),
                width_solver_sha256=hashlib.sha256(width_solver.read_bytes()).hexdigest(),
                protocols_verified=len(records["protocols"]), decisions=decisions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width-solver", type=Path, default=Path(__file__).with_name("width-forward"))
    args = parser.parse_args()
    result = verify(args.frontier, args.width_solver)
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(result["protocols_verified"], "witnesses and optimal widths verified")
