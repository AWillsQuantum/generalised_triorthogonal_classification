"""Exercise the complete fallback pipeline on actual bounded, unsupported and degenerate q11 flags."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

from resolve import HERE, ROOT, read, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    a = parser.parse_args()
    dest = a.output.resolve()
    dest.mkdir(parents=True,exist_ok=False)
    native = ROOT/"verification/unit_native_output"
    src = native/"real-cohort-tail-control"
    parent = ROOT/"data/unit30-q11-positive-cohort/q11-logical-u32be.bin"
    original = read(src/"unsupported-tensors.json")
    assert sha(parent) == original["physical_input_sha256"]
    raw = (src/"tail.fixed").read_bytes()
    assert sha(src/"tail.fixed") == original["normalized_tail_sha256"]
    counts=Counter()
    selection=[]
    for offset in range(64,len(raw),80):
        i, status = struct.unpack_from(">QB",raw,offset)
        if status==2 or (status==1 and counts[1]<2) or (status==0 and counts[0]<1):
            selection.append(i)
            counts[status]+=1
    assert counts=={0:1,1:2,2:10}
    physical=dest/"physical.bin"
    with parent.open("rb") as source, physical.open("wb") as out:
        for i in selection:
            source.seek(44*i)
            row=source.read(44)
            assert len(row)==44
            out.write(row)
    def save(p,v):
        p.write_text(json.dumps(v,indent=2)+"\n")
    def run(script,*args):
        subprocess.run([sys.executable,"-B",str(script),*map(str,args)],check=True)
    proof=dest/"physical.json"
    save(proof,dict(schema="d2-projective-canonical-pilot-v1",scope="Thirteen physically selected cohort records",
                    n=30,k=11,input_source=original["physical_input_sha256"],ordinals=selection,
                    files={physical.name:sha(physical)}))
    plan=dest/"plan.json"
    run(native/"plan.py","--input",physical,"--proof",proof,"--proof-sha256",sha(proof),"--pilot","--chunk",4,"--output",plan)
    campaign=dest/"campaign"
    worker=native/"build-v2/worker"
    checker=native/"build-v2/audit"
    run(native/"run.py","--plan",plan,"--plan-sha256",sha(plan),"--input",physical,"--output",campaign,
        "--worker",worker,"--worker-build-sha256",sha(worker.with_suffix(".build.json")),
        "--audit",checker,"--audit-build-sha256",sha(checker.with_suffix(".build.json")),
        "--workers",2,"--memory-mib",3072,"--total-memory-mib",8192,"--seconds",200,"--local-no-address-cap")
    report=campaign/"shard-0000-of-0001.json"
    reports=dest/"reports.json"
    save(reports,[dict(file=report.name,sha256=sha(report))])
    collector=native/"collect-build/collect"
    groupdir=dest/"groups"
    run(native/"collect.py","--plan",plan,"--plan-sha256",sha(plan),"--campaign",campaign,
        "--identity-sha256",sha(campaign/"identity.json"),"--reports",reports,"--reports-sha256",sha(reports),
        "--worker",collector,"--build-sha256",sha(collector.with_suffix(".build.json")),"--output",groupdir)
    group=groupdir/"groups.json"
    assert read(group)["unsupported"] == 10 and not read(group)["complete_physical_domain"]
    resolved=dest/"resolved"
    run(HERE/"resolve.py","--groups",group,"--expected-sha256",sha(group),physical,resolved)
    replay=dest/"replay"
    run(HERE/"publish.py","--groups",group,"--expected-sha256",sha(group),physical,resolved,replay)
    seal=replay/"resolution.json"
    assert read(seal)["complete_for_unsupported_domain"] and read(seal)["prior_class_matches"] == 7
    prior=native/"prior_registry/retained/manifest.json"
    output=dest/"frontier.jsonl.gz"
    run(native/"export_frontier.py","--groups",group,"--groups-sha256",sha(group),"--prior",prior,
        "--prior-sha256",sha(prior),"--fallback",seal,"--fallback-sha256",sha(seal),
        "--output",output,"--allow-incomplete-cohort")
    publication=read(output.with_suffix(".gz.report.json"))
    assert publication["known_fallback_classes"]==7 and publication["prior_classes_retained"]==44707
    save(dest/"audit.json",dict(status="PASS",scope="Finite physical control including all three native statuses",
         selected=len(selection),bounded=2,unsupported=10,degenerate=1,prior_fallback_classes=7,
         groups_sha256=sha(group),fallback_sha256=sha(seal),export_sha256=sha(output)))


if __name__=="__main__":
    main()
