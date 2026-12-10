"""Reconcile every retained length-30 logical task with its physical or Pareto coverage source."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/"baseline/indexed_domain"))
from json_stream import object_events


def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    assert __debug__
    evidence={}
    def bind(s):
        f=D2/s
        pin=sha(f)
        assert evidence.setdefault(s,pin)==pin
        return pin
    def read(s):
        bind(s)
        return json.loads((D2/s).read_bytes())
    verified=read("analysis/logical-pruning30-verification.json")
    chunks=read("analysis/logical-pruning30-chunk-audit.json")
    selected=read("analysis/logical-survivors30.json")
    assert verified["passed"] and chunks["passed"] and verified["certificate_sha256"]==bind("analysis/logical-pruning30.json")
    assert verified["certificate_sha256"]==selected["exclusion_certificate_sha256"]==chunks["certificate_sha256"]
    assert chunks["selection_sha256"]==evidence["analysis/logical-survivors30.json"]
    assert selected["manifest_sha256"]==verified["manifest_sha256"]==chunks["domain_sha256"]==bind("data/tasks30.json")
    ids=set(selected["task_indices"])
    assert len(ids)==selected["selected_count"]==verified["survivors"] and len(ids)==len(selected["task_indices"])
    ranks=Counter();tasks={};count=checks=0
    for kind,name,v in object_events(D2/"data/tasks30.json"):
        if kind=="item" and name=="tasks":
            assert v["n"]==30 and v["index"]==count
            count+=1
            if v["index"] in ids:
                tasks[v["index"]]=v;ranks[v["r"]]+=1
        if kind=="item" and name=="check_spaces":checks+=1
    assert count==selected["task_count"]==verified["tasks_verified"] and checks==verified["check_spaces_verified"]
    assert set(tasks)==ids and len(ids)+verified["excluded"]==count
    high=read("results/n30-ranks3-through8-coverage.json")
    assert high["status"]=="PASS" and high["complete_within_stated_scope"] and high["domain_sha256"]==verified["manifest_sha256"]
    assert set(map(int,high["task_coverage"]))=={i for i,t in tasks.items() if t["r"]>=3}
    r2=read("results/rank2-n30-v1/certification.json")
    cover=read("results/rank2-n30-v1/task-coverage.json")
    assert r2["status"]=="PASS" and r2["complete_retained_rank2_tasks"]
    assert r2["files"]["task-coverage.json"]==evidence["results/rank2-n30-v1/task-coverage.json"]
    assert cover["status"]=="PASS" and {x["task"]["index"] for x in cover["tasks"]}=={i for i,t in tasks.items() if t["r"]==2}
    for x in cover["tasks"]:assert x["task"]==tasks[x["task"]["index"]]
    small=read("results/unit-levels-through-nine-30-32.json")
    assert small["status"]=="PASS"
    units={t["k"]:t for t in tasks.values() if t["r"]==1}
    assert sorted(units)==list(range(5,15))
    assert all(t["check_rows"]==[2**30-1] for t in units.values())
    for k,t in units.items():
        if k<=9:assert small["levels"][f"30/{t['index']}"]["task"]==t
    for k in (12,13):
        t=read(f"results/unit30-q{k}-v1/task.json")
        assert t["task"]==units[k] and t["domain_sha256"]==verified["manifest_sha256"]
        r=read(f"results/unit30-q{k}-v1/unit{k}-pareto-task.json")
        assert r["task_complete_for_pareto"] and r["task"]==units[k]
    maximum=read("results/sector-q14-through31.json")
    assert maximum["sector_complete"] and maximum["exact_distance"]==2 and maximum["intrinsic_dimension"]==14
    assert all(v["n"]==30 and v["N"]==v["w"]==15 for v in maximum["frontier"])
    bind("verification/alternating_reduction/STRICT_EVEN.md")
    nonalt=read("results/nonalternating-through30/certification.json")
    assert nonalt["status"]=="PASS" and nonalt["complete_within_scope"] and nonalt["maximum_input_length"]==30
    prior=read("results/through29-certification.json")
    assert prior["complete_within_scope"] and prior["maximum_input_length"]==29 and prior["exact_distance"]==2
    for name in ("results/n30-ranks3-through8-coverage.json","results/rank2-n30-v1/certification.json","results/through29-certification.json"):
        assert nonalt["source_certificates"][name]==evidence[name]
    result=dict(status="PASS",scope="Structural coverage and verified closed task families; full closure requires the two unit-task sector certificates named below.",
                exact_distance=2,maximum_input_length=30,whole_cutoff_complete=False,logical_tasks=count,
                check_spaces=checks,excluded=verified["excluded"],retained=len(ids),retained_by_check_rank=ranks,
                closed_physical_or_Pareto_tasks=len(ids)-2,unit_tasks_requiring_final_sector_certificates=[units[i] for i in (10,11)],
                closed_unit_tasks=[units[i]["index"] for i in units if i not in (10,11)],
                evidence=evidence,source_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(count,len(ids),dict(ranks),len(ids)-2,flush=True)


if __name__=="__main__":main()
