"""Independently verify every physical ten-dimensional witness and preserve all prior catalog aliases."""
from array import array
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
CAT=D2/"verification/alternating_catalog10"
sys.path.insert(0,str(CAT))
from check_arrays import LAYOUT,SIZE,header,sha
sys.path.insert(0,str(D2/"baseline/indexed_domain"))
from json_stream import object_events


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("positives",type=Path)
    p.add_argument("--workers",type=int,default=3)
    a=p.parse_args()
    assert __debug__ and sys.byteorder=="little" and a.workers>0
    start=time.monotonic()
    base=a.positives/"positives.json"
    exported=json.loads(base.read_bytes())
    bound_file=D2/exported["bounds"]
    assert sha(bound_file)==exported["bounds_sha256"]
    bound=json.loads(bound_file.read_bytes())
    lo=bound_file.parent/"lower-bounds-u8.bin"
    hi=bound_file.parent/"upper-bounds-u8.bin"
    for path in (lo,hi): assert sha(path)==bound["files"][path.name]
    low=lo.read_bytes();high=hi.read_bytes()
    catalog=CAT/"source/hashes.npy"
    assert sha(catalog)==bound["evidence"][str(catalog.relative_to(D2))]
    hashes=array('Q')
    with catalog.open("rb") as f:
        f.seek(header(catalog,LAYOUT["hashes"]))
        hashes.fromfile(f,SIZE)
    table=a.positives/exported["file"]
    assert sha(table)==exported["file_sha256"] and table.stat().st_size==52*exported["records"]
    plan=(i for i,(l,h) in enumerate(zip(low,high,strict=True)) if l==h==30)
    with table.open("rb") as f:
        for i in plan:
            row=f.read(52)
            assert len(row)==52 and struct.unpack_from("<IQ",row)==(i,hashes[i])
        assert not f.read(1)
    through=D2/"results/frontier-through29.json"
    earlier_cert=D2/"results/through29-certification.json"
    cert=json.loads(earlier_cert.read_bytes())
    assert cert["status"]=="PASS" and cert["complete_within_scope"] and cert["maximum_input_length"]==29
    assert sha(through)==cert["evidence"][str(through.relative_to(D2))]
    prior_hashes={hashes[i]:i for i,n in enumerate(low) if n and n<30}
    assert len(prior_hashes)==sum(v for k,v in bound["exact_input_counts"].items() if int(k)<30)
    aliases={}
    with tempfile.TemporaryDirectory(dir=a.positives) as tmp:
        directory=Path(tmp)
        native=directory/"check"
        subprocess.run(["c++","-std=c++20","-O3","-I"+str(CAT/"source"),str(HERE/"check_ten.cpp"),"-o",str(native)],check=True)
        size=4096; count=exported["records"]
        def check(first):
            n=min(size,count-first)
            result=subprocess.check_output([str(native),str(table),str(first),str(n),str(SIZE)],text=True)
            assert int(result)==n
            return n
        with ThreadPoolExecutor(max_workers=a.workers) as workers:
            assert sum(workers.map(check,range(0,count,size)))==count
        packed=directory/"prior.bin"; keys=directory/"hashes.bin"; old=[]
        with packed.open("wb") as f:
            for kind,name,row in object_events(through):
                if kind!="item" or name!="protocols" or row["intrinsic_k"]!=10:continue
                physical=[int(s[::-1],2) for s in row["generator_matrix_rows"]]
                logical=physical[:row["k"]]
                if any((x&y).bit_count()%2 for j,x in enumerate(logical) for y in logical[j:]):continue
                assert (row["k"],row["N"],row["r"],row["w"])==(10,11,1,11)
                assert physical[-1]==(1<<row["n"])-1 and row["n"]<=29
                f.write(struct.pack("<10I",*logical));old.append((row["output_id"],row["n"]))
        exe=D2/"results/alternating10-physical28/hash-physical"
        assert sha(exe)==bound["evidence"][str(exe.relative_to(D2))]
        subprocess.run([str(exe),str(packed),str(keys),"0",str(len(old))],check=True)
        for (key,),(label,n) in zip(struct.iter_unpack("<Q",keys.read_bytes()),old,strict=True):
            i=prior_hashes[key]
            assert i not in aliases and low[i]==high[i]==n
            aliases[i]=[label,n]
        assert len(aliases)==len(prior_hashes) and len(set(x[0] for x in aliases.values()))==len(aliases)
        aliases_file=a.positives/"prior-aliases.json"
        t=directory/"aliases"
        t.write_text(json.dumps(aliases,sort_keys=True,separators=(",",":"))+"\n")
        t.replace(aliases_file)
        result=dict(status="PASS",physical_matrices=count,catalog_indices_and_hashes=count,
                    preceding_costs=dict(Counter(n for _,n in aliases.values())),old_ids=len(aliases),
                    physical_check="Full physical masks, projected rank, distinct columns, check moments, and fresh physical cubic invariant for each record.",
                    positive_receipt_sha256=sha(base),bounds_sha256=sha(bound_file),
                    prior_certification_sha256=sha(earlier_cert),prior_alias_file_sha256=sha(aliases_file),
                    audit_sources={f.name:sha(f) for f in [HERE/"check_ten.py",HERE/"check_ten.cpp",CAT/"source/invariant.h"]},
                    compiled_verifier_sha256=sha(native),seconds=time.monotonic()-start)
        t=directory/"audit.json";t.write_text(json.dumps(result,indent=2)+"\n")
        t.replace(a.positives/"independent.json")
        print(count,len(aliases),flush=True)


if __name__=="__main__":
    main()
