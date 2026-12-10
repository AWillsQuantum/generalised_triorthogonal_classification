"""Run every incumbent threshold, then independently check each resulting interval."""
import argparse
from collections import Counter
import hashlib
import json
import platform
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verification"))
from width import reverse_decision, schedule


def evaluate(binary, catalogue, seconds, edges):
    contents = catalogue.read_bytes()
    protocols = json.loads(contents)["protocols"]
    tasks = [(p,w) for p in protocols for w in range(p["k"],p["N"]+1)]
    text = "".join(f"@ {p['k']} {w}\n" + "\n".join(p["generator_matrix_rows"]) + "\n"
                   for p,w in tasks)
    start = time.monotonic()
    response = subprocess.run([str(binary), "--batch", "--seconds", str(seconds),
                               "--max-hyperplanes", str(edges)], text=True,
                              input=text, check=True, capture_output=True)
    wall = time.monotonic() - start
    replies = [json.loads(s) for s in response.stdout.splitlines()]
    if len(replies) != len(tasks):
        raise ValueError("batch output has incorrect record count")
    trials = {p["index"]: [] for p in protocols}
    for (p,w), q in zip(tasks,replies):
        if (q["k"],q["n"],q["N"],q["threshold"]) != (p["k"],p["n"],p["N"],w):
            raise ValueError("output row does not match the input work order")
        trials[p["index"]].append(q)

    results = []
    for p in protocols:
        i = p["index"]
        rs = trials[i]
        negative = max((x for x in rs if x["status"]=="NO"), key=lambda x:x["threshold"], default=None)
        upper = min((x for x in rs if x["status"]=="YES"), key=lambda x:x["width_of_order"])
        lo = negative["threshold"]+1 if negative else p["k"]
        witness = schedule(p["generator_matrix_rows"],p["k"],upper["order_1based"])
        hi = witness["width"]
        if hi != upper["width_of_order"] or not lo<=hi:
            raise ValueError(f"invalid witness or inconsistent interval at {i}")
        # The independent Python implementation uses full GF(2) rank checks
        # and different memoisation. It does not apply the native density filter.
        verification = "trivial_output_count"
        if negative:
            again = reverse_decision(p["generator_matrix_rows"],p["k"],lo-1,seconds=2.0)
            verification = again["status"]
            if verification == "YES":
                raise ValueError(f"Python found a contradiction at {i}")
        results.append(dict(index=i, n=p["n"], N=p["N"], k=p["k"], d_Z=p["d_Z"],
                            output_id=p["output_id"], lower=lo, upper=hi,
                            negative_recheck=verification, order_1based=witness["order_1based"],
                            negative_replay={k:v for k,v in negative.items() if k!="cpu_seconds"}
                            if negative else None))
    return dict(schema="gt-width-reverse-incumbent-pilot-v1",
                catalogue_sha256=hashlib.sha256(contents).hexdigest(),
                native_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
                source_sha256={f:hashlib.sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
                               for f in ("reverse.hpp","reverse.cpp","width.hpp")},
                operating_system=platform.system(), architecture=platform.machine(),
                limits=dict(cpu_seconds=seconds, max_hyperplanes=edges, max_states=1000000),
                root_only_negative_decisions=sum(q["status"]=="NO" and q["visited_states"]==1
                                                 for q in replies),
                hyperplanes_examined=sum(q["hyperplanes_examined"] for q in replies),
                decision_count=len(replies), counts=dict(Counter(x["status"] for x in replies)),
                unresolved_indices=[x["index"] for x in results if x["lower"]!=x["upper"]],
                python_unresolved_indices=[x["index"] for x in results if x["negative_recheck"]=="UNKNOWN"],
                cpu_seconds=sum(x["cpu_seconds"] for x in replies), batch_wall_seconds=wall,
                results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("--seconds", type=float, default=2.0)
    parser.add_argument("--max-hyperplanes", type=int, default=50000000)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.binary.resolve(), args.catalogue,
                              args.seconds,args.max_hyperplanes), indent=2))
