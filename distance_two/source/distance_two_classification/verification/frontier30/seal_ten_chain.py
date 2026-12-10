"""Certify q10 through30 from a pinned chain of nested, disjoint physical scans."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/"verification/alternating_catalog10"))
from ten_scan_chain import frozen_sources,load as load_chain
frozen_sources()
from check_arrays import sha,LAYOUT,header,SIZE


def read(path):
    return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("chain","targets","base_bounds","positives","destination"):
        p.add_argument(name,type=Path)
    p.add_argument("--chain-sha256",required=True)
    a=p.parse_args()
    assert __debug__ and not a.destination.exists()
    evidence={}
    def bind(path):
        key=str(path.resolve().relative_to(D2));pin=sha(path)
        assert evidence.setdefault(key,pin)==pin
        return pin
    records,closure=load_chain(a.chain,a.chain_sha256,bind)
    parent=D2/"verification/projective_stream/n30-q12-audit.json"
    ancestry=records[-1]["ancestry"];bind(records[-1]["ancestry_path"])
    if ancestry.get("schema")!="d2-distributed-independent-union-v1" or ancestry.get("status")!="PASS":
        raise ValueError("An independent source ancestry certificate is required")
    if not ancestry["complete_projective_unit_sector"] or (ancestry["n"],ancestry["k"])!=(30,11):
        raise ValueError("The ancestry certificate must cover the complete length-30 eleven-row census")
    assert ancestry["parent_audit_sha256"]==bind(parent)
    assert ancestry["range_ids"]==list(range(7529))
    partition=records[-1]["partition"]
    source=partition["source"]
    assert source["coverage"]=="complete_original_native_range_union" and source["physical_checked"]
    assert source["manifest_sha256"]==ancestry["union_manifest_sha256"] and source["union_sha256"]==ancestry["union_sha256"]
    assert source["range_ids"]==ancestry["range_ids"] and source["unique"]==ancestry["unique"]
    base=read(a.base_bounds/"bounds.json")
    target=read(a.targets/"manifest.json")
    assert target["bounds_sha256"]==bind(a.base_bounds/"bounds.json") and target["targets_sha256"]==bind(a.targets/"targets.bin")
    assert base["status"]=="PASS" and base["complete_catalog_invariant_replayed"]
    for filename,digest in base["files"].items():assert bind(a.base_bounds/filename)==digest
    low=(a.base_bounds/"lower-bounds-u8.bin").read_bytes()
    high=(a.base_bounds/"upper-bounds-u8.bin").read_bytes()
    wanted={i:h for h,i in struct.iter_unpack("<QI",(a.targets/"targets.bin").read_bytes())}
    assert len(wanted)==target["targets"] and set(wanted)=={i for i,(l,h) in enumerate(zip(low,high,strict=True)) if l!=h}
    assert all(low[i]==30 and high[i]==32 for i in wanted)
    all_found=set()
    def check_scan(folder,search_folder):
        part=read(folder/"partition.json");spec=read(search_folder/"search.json");audit=read(folder/"independent-partition.json")
        assert spec["partition_sha256"]==audit["partition_sha256"]==bind(folder/"partition.json")
        assert spec["partition_audit_sha256"]==bind(folder/"independent-partition.json") and audit["status"]=="PASS"
        assert spec["status"]=="PASS" and spec["complete_partition"] and spec["n"]==30 and not spec["catalog_basis"]
        assert spec["target_sha256"]==target["targets_sha256"] and spec["bounds_sha256"]==target["bounds_sha256"]
        assert spec["sample"]==audit["remaining"]==part["parents_in_parts"] and spec["hyperplanes"]==2047*spec["sample"]
        assert spec["excluded_parents"]==audit["excluded"]==part["parents_in_cohort"]
        drivers=D2/"verification/alternating_catalog10"
        assert spec["driver_sha256"]==bind(drivers/"collect_partition.py")
        for name,pin in spec["reviewed_sources"].items():
            path={"invariant.h":"source/invariant.h","run.sbatch":"partition.sbatch"}.get(name,name)
            assert pin==bind(drivers/path)
        assert spec["hits_sha256"]==bind(search_folder/"hits.txt");bind(search_folder/"search.json")
        found=set()
        with (search_folder/"hits.txt").open() as rows:
            for line in rows:
                i,h,*logical=map(int,line.split())
                assert i not in found and wanted[i]==h and len(logical)==10
                found.add(i)
        assert len(found)==spec["resolved"]
        all_found.update(found)
        return spec["sample"]
    scanned=sum(check_scan(record["partition_folder"],record["scan_folder"]) for record in records)
    assert scanned==ancestry["unique"]==closure["physical_parents"]
    public=read(a.positives/"positives.json");independent=read(a.positives/"independent.json")
    assert independent["status"]=="PASS" and independent["positive_receipt_sha256"]==bind(a.positives/"positives.json")
    assert independent["physical_matrices"]==public["records"]
    assert independent["prior_alias_file_sha256"]==bind(a.positives/"prior-aliases.json")
    assert public["file_sha256"]==bind(a.positives/public["file"]);bind(a.positives/"independent.json")
    expected30={i for i,(l,h) in enumerate(zip(low,high,strict=True)) if l==h==30}|all_found
    assert len(expected30)==public["records"]
    with (a.positives/public["file"]).open("rb") as rows:
        for i in sorted(expected30):
            record=rows.read(52);assert len(record)==52 and struct.unpack_from("<I",record)[0]==i
        assert not rows.read(1)
    dimensions=D2/"verification/alternating_catalog10/source/dims.npy"
    assert bind(dimensions)==base["evidence"][str(dimensions.relative_to(D2))]
    with dimensions.open("rb") as f:
        f.seek(header(dimensions,LAYOUT["dims"]));dims=f.read()
    verdict=bytearray(SIZE)
    for i,(l,h,q) in enumerate(zip(low,high,dims,strict=True)):
        if q!=10:assert l==h==0;continue
        if i in expected30:verdict[i]=30
        elif l==h and 0<l<30:verdict[i]=l
        else:assert (l,h)==(32,32) or (i in wanted and i not in all_found)
    counts=Counter(n for n in verdict if n)
    assert counts[30]==public["records"] and sum(v for n,v in counts.items() if n<30)==independent["old_ids"]
    a.destination.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=a.destination.parent) as temporary:
        out=Path(temporary)/"out";out.mkdir()
        minima=out/"through30-minima-u8.bin";minima.write_bytes(verdict)
        closure["target_sha256"]=target["targets_sha256"]
        closure["base_bounds_sha256"]=target["bounds_sha256"]
        closure["target_classes_observed"]=len(all_found)
        closure["gate_source_sha256"]=sha(Path(__file__))
        closure_file=out/"scan-closure.json"
        closure_file.write_text(json.dumps(closure,indent=2)+"\n")
        for original in frozen_sources():bind(D2/original)
        bind(HERE/"ten_scan_chain.py")
        for path in ("verification/alternating_catalog10/HYPERPLANE_RESTRICTIONS.md",
                     "verification/alternating_reduction/STRICT_EVEN.md",
                     "results/restriction10-orbits26/audit.json","results/restriction10-orbits28/audit.json",
                     "results/restriction10-additional30-pilots/canonical-restriction-control.json"):
            bind(D2/path)
        report=dict(schema="d2-alternating10-through30-certification-v1",status="PASS",sector_complete_through30=True,maximum_input_length=30,distance=2,
                    intrinsic_k=10,alternating=True,minimized_costs=["n","N","w"],N=11,w=11,
                    physical_parents=scanned,projective_scan_normals=2047*scanned,classes=sum(counts.values()),
                    counts_by_minimum_n=counts,targets_examined=len(wanted),target_classes_observed=len(all_found),
                    table= minima.name,table_sha256=sha(minima),table_encoding="One byte per catalog index, zero for no eligible row through 30, otherwise the minimum n.",
                    witnesses_and_prior_aliases=str(a.positives.resolve().relative_to(D2)),
                    evidence=evidence,source_sha256=sha(Path(__file__)),
                    physical_scan_closure=dict(schema=closure["schema"],file=closure_file.name,sha256=sha(closure_file),stages=len(records)),
                    physical_parent_projective_mass=ancestry["projective_mass"])
        (out/"certification.json").write_text(json.dumps(report,indent=2)+"\n")
        out.rename(a.destination)
        print(report["classes"],report["counts_by_minimum_n"],flush=True)


if __name__=="__main__":
    main()
