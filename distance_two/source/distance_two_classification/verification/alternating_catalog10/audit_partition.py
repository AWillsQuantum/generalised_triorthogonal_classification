"""Independently replay a complete partition and test boundary, stabilizer and missing-key faults."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import random
import tempfile
from partition_compact import partition
from scan_restrictions import sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("union",type=Path)
    p.add_argument("parts",type=Path)
    p.add_argument("--covered-cohort",type=Path)
    a=p.parse_args()
    path=a.parts/"partition.json"
    doc=json.loads(path.read_bytes())
    assert __debug__ and doc["schema"]=="d2-length30-compact-restriction-parts-v1"
    def check_base(folder,record):
        assert sha(folder/"manifest.json")==record["manifest_sha256"]
        m=json.loads((folder/"manifest.json").read_bytes())
        assert sha(folder/"union.bin")==m["union_sha256"]==record["union_sha256"]
        assert m["unique"]==record["unique"] and (folder/"union.bin").stat().st_size==72*m["unique"]
    check_base(a.union,doc["source"])
    if doc["excluded_cohort"] is not None:
        assert a.covered_cohort
        check_base(a.covered_cohort,doc["excluded_cohort"])
    else:assert not a.covered_cohort
    with (a.union/"union.bin").open("rb") as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as src:
        subfile=(a.covered_cohort/"union.bin").open("rb") if a.covered_cohort else None
        try:
            sub=subfile.read(72) if subfile else b""
            end=kept=excluded=0
            step=doc["raw_parents_per_part"]
            for i,part in enumerate(doc["parts"]):
                assert part["name"]==f"part-{i:05d}.bin" and part["first_raw"]==end==i*step
                end=min(end+step,len(src)//72)
                assert end==part["end_raw"]
                parents=a.parts/part["name"]
                assert sha(parents)==part["physical_sha256"]
                selected=parents.read_bytes();off=skipped=0
                for pos in range(part["first_raw"],end):
                    rec=src[72*pos:72*(pos+1)]
                    if sub and sub[:56]==rec[:56]:
                        assert sub==rec
                        sub=subfile.read(72);skipped+=1
                    else:
                        assert not sub or rec[:56]<sub[:56]
                        assert rec[12:56]==selected[off:off+44]
                        off+=44
                assert off==len(selected)==44*part["parents"] and skipped==part["excluded"]
                kept+=off//44;excluded+=skipped
            assert not sub and 72*end==len(src) and kept+excluded==end
        finally:
            if subfile:subfile.close()
        assert kept==doc["parents_in_parts"] and excluded==doc["parents_in_cohort"]
        # Independently formed membership set exercises skipped endpoints and consecutive omissions.
        sample=[src[72*i:72*(i+1)] for i in range(min(1024,len(src)//72))]
        rng=random.Random(99424)
        members={0,len(sample)-1,63,64,65}|set(rng.sample(range(len(sample)),127))
        subset=[r for i,r in enumerate(sample) if i in members]
        with tempfile.TemporaryDirectory(dir=a.parts) as tmp:
            work=Path(tmp)
            out=partition(iter(sample),iter(subset),len(sample),64,work)
            expected=b"".join(r[12:56] for i,r in enumerate(sample) if i not in members)
            assert b"".join((work/x["name"]).read_bytes() for x in out)==expected
            altered=subset.copy()
            altered[0]=altered[0][:-1]+bytes([altered[0][-1]^1])
            rejected=0
            for malformed in (altered,[*subset,b"\xff"*72],list(reversed(subset))):
                try:partition(iter(sample), iter(malformed), len(sample),64,work)
                except AssertionError:rejected+=1
                else:raise ValueError("Accepted malformed excluded cohort")
            assert rejected==3
    receipt=dict(status="PASS",partition_sha256=sha(path),covered=end,
                 remaining=kept,excluded=excluded,partition_parts=len(doc["parts"]),
                 subset_control_records=len(sample),faults_rejected=rejected,source_sha256=sha(Path(__file__)))
    (a.parts/"independent-partition.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(end,kept,excluded,flush=True)


if __name__=="__main__":
    main()
