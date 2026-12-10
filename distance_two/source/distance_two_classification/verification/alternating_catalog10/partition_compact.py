"""Partition the sorted physical parent union into disjoint hyperplane scans, optionally reusing a cohort."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from scan_restrictions import sha

WIDTH=72
KEY=56
ROW=44


def metadata(folder):
    path=folder/"manifest.json"
    m=json.loads(path.read_bytes())
    if m["schema"]=="d2-distributed-compact-leaf-v1":
        identity=m["contract"]["identity"]
    else:
        assert m["schema"]=="d2-distributed-compact-union-v1"
        identity=m["identity"]
    domain=identity["original"]["domain"]
    assert (domain["n"],domain["k"],domain["check_rows"])==(30,11,[2**30-1])
    assert identity["record_bytes"]==WIDTH and identity["representative_rule"]=="canonical-full-rref-drop-leading-row-unit-v1"
    check=folder/"independent.json"
    assert sha(check)==m["independent_sha256"]
    proof=json.loads(check.read_bytes())
    assert proof["status"]=="PASS" and proof["unique"]==m["unique"]
    assert (folder/"union.bin").stat().st_size==WIDTH*m["unique"]
    return m,dict(type=m["schema"],coverage=m["coverage"],manifest_sha256=sha(path),unique=m["unique"],
                  range_ids=m["range_ids"],union_sha256=m["union_sha256"],independent_sha256=sha(check),
                  physical_checked=proof["physical_checked"])


def rows(path,expected):
    digest=hashlib.sha256()
    previous=b""
    count=0
    with path.open("rb") as stream:
        while chunk:=stream.read(32768*WIDTH):
            assert len(chunk)%WIDTH==0
            digest.update(chunk)
            for offset in range(0,len(chunk),WIDTH):
                record=chunk[offset:offset+WIDTH]
                assert record[:KEY]>previous
                previous=record[:KEY]
                count+=1
                yield record
    assert count==expected["unique"] and digest.hexdigest()==expected["union_sha256"]


def partition(full,subset,count,step,work):
    # Both streams include the stabilizer order after the physical key.
    # Exhaust both generators, including their terminal digest checks.
    subset=iter(subset)
    small=next(subset,None)
    total=reused=0
    parts=[]
    selected=bytearray();excluded=0
    for index,r in enumerate(full):
        if small is not None:
            assert small[:KEY]>=r[:KEY], "Excluded key absent from parent set"
        if small is not None and small[:KEY]==r[:KEY]:
            assert small==r, "Conflicting stabilizer across two compact sources"
            small=next(subset,None)
            excluded+=1;reused+=1
        else:
            selected.extend(r[12:KEY])
        total+=1
        if total%step==0 or total==count:
            name=f"part-{len(parts):05d}.bin"
            path=work/name
            path.write_bytes(selected)
            begin=(index//step)*step
            number=len(selected)//ROW
            assert number+excluded==total-begin
            parts.append(dict(name=name,first_raw=begin,end_raw=total,parents=number,excluded=excluded,
                              physical_sha256=hashlib.sha256(selected).hexdigest()))
            selected.clear()
            excluded=0
    assert small is None and total==count and not selected
    assert sum(x["excluded"] for x in parts)==reused
    return parts


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("union",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--covered-cohort",type=Path)
    p.add_argument("--raw-parents-per-part",type=int,default=524288)
    a=p.parse_args()
    assert __debug__ and a.raw_parents_per_part>0 and not a.output.exists()
    m,source=metadata(a.union)
    included=rows(a.union/"union.bin",m)
    omitted=()
    cohort=None
    if a.covered_cohort:
        sub,cohort=metadata(a.covered_cohort)
        assert set(sub["range_ids"])<=set(m["range_ids"])
        omitted=rows(a.covered_cohort/"union.bin",sub)
    a.output.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as temp:
        work=Path(temp)/"out";work.mkdir()
        parts=partition(included,omitted,m["unique"],a.raw_parents_per_part,work)
        n=sum(r["parents"] for r in parts)
        skipped=sum(r["excluded"] for r in parts)
        assert skipped==(cohort["unique"] if cohort else 0) and n+skipped==m["unique"]
        receipt=dict(schema="d2-length30-compact-restriction-parts-v1",source=source,
                     excluded_cohort=cohort,parts=parts,parents_in_parts=n,parents_in_cohort=skipped,
                     raw_parents_per_part=a.raw_parents_per_part,code_sha256=sha(Path(__file__)),
                     complete_restriction_scan=False)
        (work/"partition.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        work.rename(a.output)
        print(len(parts),n,skipped,flush=True)


if __name__=="__main__":
    main()
