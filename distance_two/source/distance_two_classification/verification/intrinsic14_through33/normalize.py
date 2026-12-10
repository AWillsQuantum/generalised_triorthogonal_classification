"""Normalize hash-pinned unit-check parts and directly replay every positive basis."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

RECORD = struct.Struct(">15I")
SOURCE = "79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc"
TERMS = [(i,j,k) for k in range(14) for i,j in
         [(k,k), *[(i,i) for i in range(k)], *[(i,j) for i in range(k) for j in range(i+1,k)]]]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def packed(d):
    return (json.dumps(d,sort_keys=True,separators=(",",":"))+"\n").encode()


def coefficients(rows):
    words = [0]*8
    for t,(i,j,k) in enumerate(TERMS):
        words[t//64] |= ((rows[i]&rows[j]&rows[k]).bit_count() & 1) << (t%64)
    return words


def replay(rows, basis):
    assert len(basis) == 14
    pivots = {}
    image = []
    for v in basis:
        assert 0 < v < 1 << 14
        reduced = v
        while reduced and (b := reduced.bit_length()) in pivots: reduced ^= pivots[b]
        assert reduced
        pivots[reduced.bit_length()] = reduced
        x=0
        while v:
            low=v&-v
            x ^= rows[low.bit_length()-1]
            v ^= low
        image.append(x)
    return coefficients(image)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("source","inputs","output","worker"): p.add_argument(key,type=Path)
    p.add_argument("--shards",type=int,required=True); p.add_argument("--shard",type=int,required=True)
    p.add_argument("--workers",type=int,required=True)
    args=p.parse_args()
    assert __debug__ and 0<=args.shard<args.shards and args.workers>=1
    manifest_file=args.source/"manifest.json"
    snapshot=sha(manifest_file)
    assert args.source.name=="unit32-norm14-"+snapshot[:16]
    m=json.loads(manifest_file.read_bytes())
    for name,digest in m["scripts"].items():
        assert sha(args.source/name)==digest
    assert sha(args.inputs/"inputs.json")==m["input_sha256"]
    index=json.loads((args.inputs/"inputs.json").read_bytes())
    buildfile=args.worker.with_suffix(".build.json")
    assert sha(buildfile)==m["build_sha256"] and sha(args.worker)==m["worker_sha256"]
    build=json.loads(buildfile.read_bytes())
    assert build["binary_sha256"]==m["worker_sha256"] and build["inputs"]["source_sha256"]==SOURCE
    assert index["schema"]=="d2-intrinsic14-normalization-input-v1"
    assert len(TERMS)==469
    args.output.mkdir(parents=True,exist_ok=True)
    parts=sorted(index["parts"],key=lambda name:(name!="prior.bin",name))[args.shard::args.shards]
    def process(name):
        spec=index["parts"][name]
        raw=(args.inputs/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==spec["sha256"] and len(raw)==RECORD.size*spec["records"]
        target=args.output/(name+".jsonl")
        receipt=target.with_suffix(".receipt.json")
        binding=dict(part=name,input_sha256=spec["sha256"],snapshot_sha256=snapshot,worker_sha256=m["worker_sha256"])
        if receipt.exists():
            v=json.loads(receipt.read_bytes())
            assert v["binding"]==binding and v["output_sha256"]==sha(target)
            return
        tmp=target.with_suffix(".writing")
        bounded=0; count=0; started=time.monotonic()
        with tmp.open("wb") as output:
            for start in range(0,len(raw),32*RECORD.size):
                batch=list(RECORD.iter_unpack(raw[start:start+32*RECORD.size]))
                values=[coefficients(rec[1:]) for rec in batch]
                payload="".join(" ".join(map(str,[14,*w]))+"\n" for w in values)
                run=subprocess.run([str(args.worker)],input=payload,capture_output=True,text=True,check=True,timeout=300)
                for rec,line in zip(batch,run.stdout.splitlines(),strict=True):
                    a=json.loads(line)
                    assert a["q"]==14
                    if a["bounded"]:
                        assert replay(rec[1:],a["basis"])==a["words"]
                        bounded+=1
                    else:
                        assert "basis" not in a and "words" not in a
                    output.write(packed([rec[0],a]))
                    count+=1
        assert count==spec["records"]
        tmp.replace(target)
        tmp_receipt=receipt.with_suffix(".writing")
        tmp_receipt.write_bytes(packed(dict(binding=binding,records=count,bounded=bounded,
                                            output_sha256=sha(target),seconds=time.monotonic()-started)))
        tmp_receipt.replace(receipt)
        print(name,count,bounded,flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(process,parts))


if __name__=="__main__":
    main()
