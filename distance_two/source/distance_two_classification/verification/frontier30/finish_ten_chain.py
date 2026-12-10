"""Finish q10 with the independently verified old, preload and complete nested canonical cohorts."""
import argparse
import fcntl
import json
from pathlib import Path
import tempfile
from finish_ten import CAT,DATA,HERE,RESULTS,ROOT,expect,fetch_residual,read,run,sha
from preload_ten import PARTS as PRELOAD_PARTS, CANONICAL as PRELOAD, SCANNED as PRELOAD_SCAN


def relative(path):
    return str(path.resolve().relative_to(ROOT))


def finish(watch):
    full = RESULTS/"unit30-q11-complete"
    ready = full/"availability.json"
    expect(ready,watch)
    evidence = read(ready)
    assert evidence["status"] == "PASS"
    for name in ("compact/manifest.json","compact/independent.json","compact/union.bin","compact/ranks.bin",
                 "ancestry-audit.json"):
        assert sha(full/name) == evidence["files"][name]
    proof = read(full/"ancestry-audit.json")
    assert proof["status"] == "PASS" and proof["complete_projective_unit_sector"] and proof["range_ids"] == list(range(7529))
    assert proof["index_sha256"] == sha(full/"parent-index.json") and (proof["n"],proof["k"]) == (30,11)
    expect(PRELOAD/"union.bin",watch)
    expect(PRELOAD_PARTS/"independent-partition.json",watch)
    partial = read(PRELOAD/"ancestry.json")
    assert partial["status"] == "PASS" and not partial["complete_projective_unit_sector"]
    assert partial["union_sha256"] == sha(PRELOAD/"union.bin") and partial["index_sha256"] == proof["index_sha256"]
    parts = DATA/"restriction30-after-preload-parts"
    if not (parts/"partition.json").is_file():
        run(CAT/"partition_compact.py",full/"compact",parts,"--covered-cohort",PRELOAD,"--raw-parents-per-part",4194304)
    if not (parts/"independent-partition.json").is_file():
        run(CAT/"audit_partition.py",full/"compact",parts,"--covered-cohort",PRELOAD)
    inventory = read(parts/"partition.json")
    assert inventory["source"]["union_sha256"] == proof["union_sha256"]
    assert inventory["excluded_cohort"] == read(PRELOAD_PARTS/"partition.json")["source"]
    target = RESULTS/"alternating10-targets-pm62918485"
    base = RESULTS/"alternating10-bounds-pm62918485"
    residual = RESULTS/"restriction30-after-preload-audited"
    if not (residual/"search.json").exists():
        assert inventory["parents_in_parts"] > 0
        script = CAT/"launch_partition.py"
        args = [parts,target,"--site","engaging","--modulus",1,"--residues",0,
                "--parts-per-job",1,"--workers",16,"--parallel-jobs",16,"--minutes",35]
        stage = Path(run(script,*args,"--prepare-only",capture=True))
        run(script,*args)
        reg = ROOT/"cluster"/(stage.name+"-job.json")
        assert read(reg)["partition_sha256"] == sha(parts/"partition.json")
        collected = RESULTS/"engaging"/stage.name
        fetch_residual([(reg,stage,collected)])
        run(CAT/"collect_partition.py",parts,target,residual,"--source",stage,collected)
    first_scan = RESULTS/"restriction30-pm62920946-audited"
    scans = [first_scan,PRELOAD_SCAN,residual]
    first_part = DATA/"restriction30-pm62920946-parts"
    first_ancestry = RESULTS/"perlmutter/compact-cohort-a985d61b18e4e02b/ancestry.json"
    stages = []
    for scan,p,ancestry in zip(scans,[first_part,PRELOAD_PARTS,parts],
                               [first_ancestry,PRELOAD/"ancestry.json",full/"ancestry-audit.json"],strict=True):
        expect(scan/"search.json",watch)
        sr = read(scan/"search.json")
        assert sr["complete_partition"] and sr["partition_sha256"] == sha(p/"partition.json")
        assert sr["target_sha256"] == sha(target/"targets.bin")
        stages.append(dict(scan=relative(scan),scan_sha256=sha(scan/"search.json"),partition=relative(p),
                           partition_sha256=sha(p/"partition.json"),partition_audit_sha256=sha(p/"independent-partition.json"),
                           ancestry=relative(ancestry),ancestry_sha256=sha(ancestry)))
    assert sum(read(d/"search.json")["sample"] for d in scans) == proof["unique"]
    chain = RESULTS/"restriction30-nested-chain.json"
    plan = dict(schema="d2-ten-nested-scan-chain-plan-v1",index=relative(full/"parent-index.json"),
                index_sha256=sha(full/"parent-index.json"),stages=stages)
    if chain.exists():
        assert read(chain) == plan
    else:
        tmp = chain.with_suffix(".tmp")
        tmp.write_text(json.dumps(plan,indent=2)+"\n")
        tmp.replace(chain)
    refined = RESULTS/"alternating10-bounds-full30-restrictions"
    if not (refined/"bounds.json").is_file():
        with tempfile.TemporaryDirectory(dir=RESULTS) as work:
            path = Path(work)/"refined"
            run(CAT/"refine_supports.py",base,path,*[x for d in scans for x in ("--physical",d)])
            path.rename(refined)
    witnesses = RESULTS/"alternating10-length30-positives"
    run(HERE/"export_ten.py",refined,witnesses)
    if not (witnesses/"independent.json").is_file():
        run(HERE/"check_ten.py",witnesses)
    sector = RESULTS/"alternating10-through30"
    if not (sector/"certification.json").is_file():
        run(HERE/"seal_ten_chain.py",chain,target,base,witnesses,sector,"--chain-sha256",sha(chain))
    run(HERE/"ten_table.py","table",sector,witnesses,sector/"frontier.csv.gz")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    assert __debug__
    with (ROOT/"cluster/finish-ten-chain.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        finish(args.watch)
