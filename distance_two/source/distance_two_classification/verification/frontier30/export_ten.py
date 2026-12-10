"""Verify and materialize the exact length-30 witnesses in a catalog bounds snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
CAT=D2/"verification/alternating_catalog10"
sys.path.insert(0,str(CAT))
from check_arrays import LAYOUT, SIZE, header, sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bounds",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    bound=json.loads((a.bounds/"bounds.json").read_bytes())
    assert __debug__ and bound["status"]=="PASS" and bound["complete_catalog_invariant_replayed"]
    assert (bound["full_footprint"],bound["compressed_footprint"],bound["exact_distance"])==(11,11,2)
    files={name:a.bounds/name for name in bound["files"]}
    for name,file in files.items():
        assert sha(file)==bound["files"][name]
    data=CAT/"source"
    source=CAT/"source.json"
    assert sha(source)==bound["evidence"][str(source.relative_to(D2))]
    meta=json.loads(source.read_bytes())
    command=[]
    for name in ("forms","corrections_rm6","dims","hashes"):
        path=data/(name+".npy")
        assert sha(path)==meta["files"][path.name]["sha256"]
        command.extend([str(path),str(header(path,LAYOUT[name]))])
    short=json.loads(files["shorter-supports.json"].read_bytes())
    inputs=[HERE/"export_ten.cpp", CAT/"verify_support.cpp",CAT/"cubic.hpp",data/"invariant.h",
            CAT/"check_arrays.py", Path(__file__)]
    a.out.mkdir(parents=True,exist_ok=True)
    cert=a.out/"positives.json"
    output=a.out/"witnesses-u32-u64-10u32le.bin"
    if cert.exists():
        old=json.loads(cert.read_bytes())
        assert old["bounds_sha256"]==sha(a.bounds/"bounds.json") and old["file_sha256"]==sha(output)
        assert old["source_sha256"]=={str(f.relative_to(D2)):sha(f) for f in inputs}
        print(old["records"],flush=True)
        return
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        scratch=Path(tmp)
        exe=scratch/"export-ten"
        compile_args=["c++","-O3","-std=c++20","-I"+str(data),str(inputs[0]),"-o",str(exe)]
        subprocess.run(compile_args,check=True)
        changes=scratch/"changes.bin"
        with changes.open("wb") as f:
            for i,points in sorted((int(key),value) for key,value in short.items()):
                assert len(points)==30 and points==sorted(set(points)) and all(0<=x<1024 for x in points)
                f.write(struct.pack("<I30H",i,*points))
        dest=scratch/"output.bin"
        run=[str(exe),*command,str(files["lower-bounds-u8.bin"]),str(files["upper-bounds-u8.bin"]),
             str(changes),str(SIZE),str(dest)]
        direct,corrected=map(int,subprocess.check_output(run,text=True).split())
        total=direct+corrected
        assert corrected==len(short) and total==bound["exact_input_counts"]["30"]
        assert dest.stat().st_size==52*total
        receipt=dict(status="PASS",scope="Every intrinsic-ten alternating catalog row proved to first occur at 30 by the bound snapshot.",
                    sector_complete=bound["remaining_classes"]==0,unresolved_at_source=bound["remaining_classes"],
                    n=30,N=11,w=11,k=10,r=1,d_Z=2,error_coefficient=435,
                    output_equivalence="GL(10,2) orbit of the alternating trilinear form, equivalently CNOT and S",
                    bounds=str((a.bounds/"bounds.json").resolve().relative_to(D2)),bounds_sha256=sha(a.bounds/"bounds.json"),
                    records=total,direct=direct,overrides=corrected,file=output.name,file_sha256=sha(dest),
                    encoding="52 little-endian bytes sorted by catalog index: uint32 catalog index, uint64 orbit invariant, ten uint32 logical masks. The final check is 2^30-1. Column 1 is bit zero; use order 1 through 30.",
                    width="Every record has physical rank 11 after deleting the last input. Every order has final-cut width 11 because every physical row has even weight; the given order attains the row-count upper bound.",
                    compiled_worker_sha256=sha(exe),source_sha256={str(f.relative_to(D2)):sha(f) for f in inputs},
                    source_catalog_sha256=sha(source))
        dest.replace(output)
        summary=scratch/"receipt.json"
        summary.write_text(json.dumps(receipt,indent=2)+"\n")
        summary.replace(cert)
        print(total,direct,corrected,flush=True)


if __name__=="__main__":
    main()
