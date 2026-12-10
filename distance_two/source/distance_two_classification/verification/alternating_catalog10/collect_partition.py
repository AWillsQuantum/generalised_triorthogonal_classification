"""Audit every completed block and unite target witnesses over assigned disjoint parents."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import tempfile

from check_arrays import sha

D2=Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("partition",type=Path)
    p.add_argument("targets",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--source",nargs=2,metavar=("STAGED_PACKAGE","LOCAL_RESULTS"),action="append",required=True)
    p.add_argument("--allow-selected-parts",action="store_true",help="Only report covered input ranges")
    a=p.parse_args()
    assert __debug__ and not a.output.exists()
    part_file=a.partition/"partition.json"
    pp=read(part_file);parts=pp["parts"];pin=sha(part_file)
    replay=a.partition/"independent-partition.json";v=read(replay)
    assert v["status"]=="PASS" and v["partition_sha256"]==pin and v["remaining"]==pp["parents_in_parts"]
    tar=read(a.targets/"manifest.json")
    assert sha(a.targets/"targets.bin")==tar["targets_sha256"]
    wanted={i:h for h,i in struct.iter_unpack("<QI",(a.targets/"targets.bin").read_bytes())}
    assert len(wanted)==tar["targets"]
    code=Path(__file__).resolve().parent
    reviewed={name:sha(code/name) for name in (
        "scan_partition.py","scan_restrictions.py","restrict_hyperplanes.cpp","restrict_selected.cpp",
        "restrict_normal_orbits.cpp","fourword_selector.hpp","parent_normal_orbits.hpp","cubic.hpp")}
    reviewed["invariant.h"]=sha(code/"source/invariant.h")
    reviewed["run.sbatch"]=sha(code/"partition.sbatch")
    covered={};witness={};totals=[0]*6
    for staged,local_result in a.source:
        stage=Path(staged);local=Path(local_result)
        planpath=stage/"plan.json";plan=read(planpath);stagepin=sha(planpath)
        assert stage.name=="ten-parts-"+stagepin[:16] and plan["partition_sha256"]==pin
        assert plan["files"]==dict(reviewed,**{"targets.bin":tar["targets_sha256"],
                                                "targets.json":sha(a.targets/"manifest.json")})
        for name,digest in plan["files"].items(): assert sha(stage/name)==digest
        for idx in (i for lane in plan["lanes"] for i in lane):
            root=local/f"part-{idx:05d}";part=parts[idx]
            assert idx not in covered
            seal=root/"complete.json";end=read(seal);searchfile=root/"scan/search.json";search=read(searchfile)
            config=root/"input/manifest.json";m=read(config)
            ident=search["identity"]
            assert end==dict(part=idx,plan_sha256=stagepin,partition_sha256=pin,physical_sha256=part["physical_sha256"],
                             search_sha256=sha(searchfile),parents=part["parents"],hits=search["resolved"],
                             target_sha256=tar["targets_sha256"])
            assert m["files"]==dict(plan["files"],**{"parents-u32be.bin":part["physical_sha256"]})
            assert sha(a.partition/part["name"])==part["physical_sha256"]==ident["parent_file_sha256"]
            assert m["part"]==idx and m["partition_sha256"]==pin and m["plan_sha256"]==stagepin
            assert m["first"]==0 and m["end"]==m["parents"]==part["parents"]
            assert m["four_word_selection"] and m["parent_normal_orbits"] and m["n"]==30 and m["block"]==plan["block"]
            assert ident["package_sha256"]==sha(config) and ident["target_sha256"]==tar["targets_sha256"]
            assert ident["native_sha256"]==sha(root/"scan/restrict-normal-orbits")
            assert search["status"]=="PASS" and search["parent_normal_orbits"] and search["source_sha256"]==plan["files"]["restrict_normal_orbits.cpp"]
            assert search["bounds_sha256"]==tar["bounds_sha256"] and search["n"]==30 and search["first_parent"]==0
            assert search["end_parent"]==search["sample"]==part["parents"]
            aggregate=[0]*6;part_hits={}
            starts=range(0,part["parents"],m["block"])
            assert set(search["parts"])=={str(first) for first in starts}
            for first in starts:
                expected=min(m["block"],part["parents"]-first)
                base=root/"scan"/f"hits-{first:08d}.json"
                rec=read(base);hit_file=base.with_suffix(".txt")
                assert sha(base)==search["parts"][str(first)] and sha(hit_file)==rec["sha256"]
                assert rec["identity"]==ident and rec["first"]==first and rec["counts"][:2]==[expected,expected*2047]
                ns=rec["counts"];assert len(ns)==6 and all(x>=0 for x in ns) and ns[1:]==sorted(ns[1:],reverse=True)
                single={}
                for line in hit_file.read_bytes().splitlines(keepends=True):
                    i,h,*rr=map(int,line.split())
                    assert wanted[i]==h and i not in single and len(rr)==10 and all(0<x<1<<30 for x in rr)
                    single[i]=line
                    part_hits.setdefault(i,line)
                assert len(single)==ns[-1]
                aggregate=[x+y for x,y in zip(aggregate,ns,strict=True)]
            merged=root/"scan/hits.txt"
            assert merged.read_bytes()==b"".join(part_hits.values()) and sha(merged)==search["hits_sha256"]
            assert aggregate[:5]==[part["parents"],search["hyperplanes"],search["projective_hyperplanes"],
                                   search["selected_projective_hyperplanes"],search["intrinsic10_hyperplanes"]]
            assert len(part_hits)==search["resolved"]
            for i,line in part_hits.items():witness.setdefault(i,line)
            totals=[x+y for x,y in zip(totals,aggregate,strict=True)]
            covered[idx]=dict(package=stage.name,plan_sha256=stagepin,seal_sha256=sha(seal),search_sha256=sha(searchfile),parents=aggregate[0])
    complete=set(covered)=={i for i,s in enumerate(parts) if s["parents"]}
    assert complete or a.allow_selected_parts
    a.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        out=Path(tmp)/"out";out.mkdir()
        target=out/"hits.txt"
        with target.open("wb") as f:
            for i in sorted(witness):f.write(witness[i])
        result=dict(status="PASS",n=30,scope="Only the supplied compact-source partition. Global ancestry and any excluded-cohort scan are separate.",
                    sample=totals[0],hyperplanes=totals[1],projective_hyperplanes=totals[2],
                    selected_projective_hyperplanes=totals[3],intrinsic10_hyperplanes=totals[4],per_block_hits=totals[5],
                    resolved=len(witness),hits_sha256=sha(target),catalog_basis=False,bounds_sha256=tar["bounds_sha256"],
                    target_sha256=tar["targets_sha256"],partition_sha256=pin,partition_audit_sha256=sha(replay),
                    complete_partition=complete,excluded_parents=pp["parents_in_cohort"],parts=covered,
                    reviewed_sources=reviewed,driver_sha256=sha(Path(__file__)))
        (out/"search.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
        out.rename(a.output)
        print(complete,totals[0],len(witness),flush=True)


if __name__=="__main__":
    main()
