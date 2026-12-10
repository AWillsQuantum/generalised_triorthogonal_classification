"""Read the compact intrinsic-ten matrices and export their certified through-30 costs."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/"verification/alternating_catalog10"))
from check_arrays import LAYOUT,SIZE,header,sha
sys.path.insert(0,str(D2/"baseline/indexed_domain"))
from json_stream import object_events
sys.path.insert(0,str(D2.parent/"research/verification"))
from width import schedule

RECORD=struct.Struct("<IQ10I")
FIELDS=("output_id","intrinsic_k","d_Z","n","N","w","r","k")


def read(path):
    return json.loads(path.read_bytes())


def sources(folder):
    pub=read(folder/"positives.json")
    evidence=read(folder/"independent.json")
    assert pub["status"]==evidence["status"]=="PASS" and evidence["positive_receipt_sha256"]==sha(folder/"positives.json")
    path=folder/pub["file"]
    assert path.stat().st_size==pub["records"]*RECORD.size and sha(path)==pub["file_sha256"]
    old=folder/"prior-aliases.json"
    assert sha(old)==evidence["prior_alias_file_sha256"]
    return path,{int(i):v for i,v in read(old).items()}


def witness(folder,index):
    physical,earlier=sources(folder)
    if index in earlier:
        label,n=earlier[index]
        path=D2/"results/frontier-through29.json"
        old=read(D2/"results/through29-certification.json")
        assert sha(path)==old["evidence"][str(path.relative_to(D2))]
        for kind,field,v in object_events(path):
            if kind=="item" and field=="protocols" and v["output_id"]==label and v["n"]==n:
                return dict(v,catalog_index=index)
        raise ValueError("Prior witness missing")
    with physical.open("rb") as f:
        low,high=0,physical.stat().st_size//RECORD.size
        while low<high:
            mid=(low+high)//2
            f.seek(mid*RECORD.size)
            i,key,*logical=RECORD.unpack(f.read(RECORD.size))
            if i==index:
                strings=[format(x,"030b")[::-1] for x in [*logical,(1<<30)-1]]
                timing=schedule(strings,10,list(range(1,31)))
                assert timing["width"]==11 and timing["live_rows"][-1]==11
                return dict(output_id=f"A10_{key:016x}",catalog_index=i,intrinsic_k=10,d_Z=2,k=10,r=1,
                            n=30,N=11,w=11,error_coefficient=435,logical_rows=logical,check_rows=[(1<<30)-1],
                            generator_matrix_rows=strings,schedule=timing)
            if i<index:low=mid+1
            else:high=mid
    raise ValueError("Catalog entry has no witness in this snapshot")


def export(sector,folder,out):
    seal=read(sector/"certification.json")
    assert seal["status"]=="PASS" and seal["sector_complete_through30"] and seal["maximum_input_length"]==30
    assert seal["schema"]=="d2-alternating10-through30-certification-v1"
    assert out.resolve()==(sector/"frontier.csv.gz").resolve()
    assert folder.resolve()==D2/seal["witnesses_and_prior_aliases"]
    physical,earlier=sources(folder)
    table=sector/seal["table"]
    assert sha(table)==seal["table_sha256"]
    minima=table.read_bytes();assert len(minima)==SIZE
    output_count=0
    with tempfile.NamedTemporaryFile(dir=out.parent,delete=False) as dest:
        temporary=Path(dest.name)
    try:
        with physical.open("rb") as f,temporary.open("wb") as compressed:
            with gzip.GzipFile(fileobj=compressed,mode="wb",filename="",mtime=0,compresslevel=6) as gz:
                with io.TextIOWrapper(gz,encoding="utf-8",newline="") as text:
                    writer=csv.writer(text,lineterminator="\n");writer.writerow(FIELDS)
                    for i,n in enumerate(minima):
                        if not n:continue
                        if n<30:
                            label,cost=earlier[i];assert cost==n
                        else:
                            idx,key,*_=RECORD.unpack(f.read(RECORD.size));assert idx==i and n==30
                            label=f"A10_{key:016x}"
                        writer.writerow((label,10,2,n,11,11,1,10))
                        output_count+=1
            assert not f.read(1)
        assert output_count==seal["classes"]
        if out.exists():assert sha(out)==sha(temporary)
        else:temporary.replace(out)
    finally:temporary.unlink(missing_ok=True)
    receipt=dict(schema="d2-alternating10-through30-frontier-v1",status="PASS",
                 certification_sha256=sha(sector/"certification.json"),rows=output_count,
                 columns=FIELDS,csv=out.name,csv_sha256=sha(out),source_sha256=sha(Path(__file__)),
                 positive_witnesses_sha256=sha(folder/"positives.json"),
                 independent_witness_check_sha256=sha(folder/"independent.json"))
    publication=sector/"publication.json"
    content=(json.dumps(receipt,indent=2)+"\n").encode()
    if publication.exists():
        assert publication.read_bytes()==content
    else:
        with tempfile.NamedTemporaryFile(dir=sector,delete=False) as tmp:
            tmp.write(content)
        Path(tmp.name).replace(publication)
    print(output_count,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    w=sub.add_parser("witness");w.add_argument("positive_folder",type=Path);w.add_argument("catalog_index",type=int)
    t=sub.add_parser("table");t.add_argument("sector",type=Path);t.add_argument("positive_folder",type=Path);t.add_argument("csv_gz",type=Path)
    a=p.parse_args()
    if a.action=="witness":
        assert 0<=a.catalog_index<SIZE
        print(json.dumps(witness(a.positive_folder,a.catalog_index),indent=2))
    else:export(a.sector,a.positive_folder,a.csv_gz)


if __name__=="__main__":
    main()
