"""Find positive basis changes to previously certified q11 outputs ahead of the final merge."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import time

from resolve import BASIS,HERE,PRIOR,PRIOR_SHA,ROOT,ROWS,WORDS,atomic_json,image,moments,rank,read,sha,spectrum,supported_indices

COHORT = ROOT/"results/unit30-q11-cohort-a985d61b18e4e02b/fallback"
COHORT_PIN = "473bb6af27d149627441b3b3c3da78eb2783f8660b3f3f46a42697256f887ca4"
EXE = HERE/"build/compare"


def known_outputs():
    assert sha(PRIOR) == PRIOR_SHA and sha(COHORT/"resolution.json") == COHORT_PIN
    receipt = read(COHORT/"resolution.json")
    path = COHORT/receipt["records"]["file"]
    assert sha(path) == receipt["records"]["sha256"]
    known = {tuple(v["output_words"]) for name,v in read(PRIOR)["classes"].items() if name.startswith("fallback-")}
    assert len(known) == 43
    claimed = [json.loads(line) for line in path.read_bytes().splitlines()]
    assert len(claimed) == receipt["records"]["classes"]
    for row in claimed:
        words = tuple(row["output_words"])
        assert row["output_id"] == "GQ11_" + "".join(f"{x:016x}" for x in words)
        known.add(words)
    return known


def verified_map(raw, target, basis):
    assert len(raw) == len(target) == 4 and len(basis) == 11
    assert all(type(i) is int and 0 < i < 2048 for i in basis) and rank(basis) == 11
    assert image(11,raw,basis) == list(target)


def search(item):
    raw, candidates = item
    for target in candidates:
        line = " ".join(map(str,[*raw,*target]))+"\n"
        out = subprocess.check_output([str(EXE),"250"],input=line,text=True,timeout=5)
        result = json.loads(out)
        if result["status"] == "matched":
            basis = result["basis"]
            verified_map(raw,target,basis)
            return dict(raw=raw,target=target,basis=basis)
        assert result["status"] in ("unresolved","different_invariant")
    return None


def collect(args):
    begin=time.monotonic()
    assert sha(EXE)==read(EXE.with_suffix(".build.json"))["binary_sha256"]
    known=known_outputs()
    inputs = {}
    unique=set()
    def add_queries(path):
        queries=read(path)
        assert queries["schema"]=="d2-q11-sparse-graph-queries-v2"
        assert queries["purpose"]=="fresh-positive-fallback-maps" and not queries["complete_physical_domain"]
        for i,query in enumerate(queries["queries"]):
            assert query["query_id"]==i and moments(query["rows"])==query["words"]
            unique.add(tuple(query["words"]))
    for file in args.registrations:
        registration=read(file)
        assert registration["schema"]=="d2-q11-positive-graph-farm-submission-v2"
        stage=ROOT/"staging"/registration["snapshot"]
        assert sha(stage/"manifest.json")==registration["manifest_sha256"]
        manifest=read(stage/"manifest.json")
        assert sha(stage/"queries.json")==manifest["files"]["queries.json"]
        add_queries(stage/"queries.json")
        inputs[str(file.resolve().relative_to(ROOT))]=sha(file)
    for name,pin in args.packet:
        path=Path(name)
        assert sha(path)==pin
        assert read(path)["official_physical_proof_sha256"]=="07a8e90c4843b1492257c74b275360b83dab67c426993f73ffa7df79acf8e211"
        add_queries(path)
        inputs[str(path.resolve().relative_to(ROOT))]=pin
    refs=defaultdict(list)
    for key in sorted(known):refs[spectrum(key)].append(key)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        words=sorted(unique)
        signatures=pool.map(spectrum,words,chunksize=8)
        tasks=[(raw,refs.get(signature,[])) for raw,signature in zip(words,signatures,strict=True)]
        positive=[v for v in pool.map(search,tasks,chunksize=1) if v is not None]
    assert len({tuple(v["raw"]) for v in positive})==len(positive)
    record=dict(schema="d2-known-q11-positive-bases-v1",status="PASS",inputs=inputs,prior_sha256=PRIOR_SHA,
                cohort_sha256=COHORT_PIN,solver_sha256=sha(EXE),source_sha256=sha(Path(__file__)),
                known_outputs=len(known),query_words=len(unique),positive_maps=positive,seconds=time.monotonic()-begin,
                scope="Explicit invertible maps to certified known outputs. An omitted query has no classification implication.")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    assert not args.output.exists()
    atomic_json(args.output,record)
    print(len(unique),len(positive),record["seconds"],flush=True)


def augment(groups,pin,physical,base,destination,source):
    assert not destination.exists() and sha(groups)==pin
    group=read(groups)
    assert sha(physical)==group["physical_ordinal_scope"]["input_sha256"] and physical.stat().st_size==group["records"]*ROWS.size
    earlier=read(base/"warm-start.json")
    assert earlier["initial_database_sha256"]==sha(base/"resolutions.sqlite")
    assert earlier["target_groups_sha256"]==pin and earlier["physical_sha256"]==group["physical_ordinal_scope"]["input_sha256"]
    record=read(source)
    assert record["status"]=="PASS" and record["schema"]=="d2-known-q11-positive-bases-v1"
    assert record["prior_sha256"]==PRIOR_SHA and record["cohort_sha256"]==COHORT_PIN and record["solver_sha256"]==sha(EXE)
    assert record["source_sha256"]==sha(Path(__file__)) and all(sha(ROOT/k)==v for k,v in record["inputs"].items())
    known=known_outputs()
    maps={}
    for row in record["positive_maps"]:
        raw,target,basis=(tuple(row[k]) for k in ("raw","target","basis"))
        verified_map(raw,target,basis)
        assert target in known and raw not in maps
        maps[raw]=(target,basis)
    with tempfile.TemporaryDirectory(dir=destination.parent)as temporary:
        directory=Path(temporary)/"seed"
        shutil.copytree(base,directory)
        inserted=matched=0
        with closing(sqlite3.connect(directory/"resolutions.sqlite")) as db,db,physical.open("rb") as f:
            anchors={c for c, in db.execute("SELECT canonical FROM anchors")}
            prior={WORDS.pack(*v["output_words"]) for name,v in read(PRIOR)["classes"].items() if name.startswith("fallback-")}
            for index in supported_indices(groups):
                f.seek(index*ROWS.size)
                raw=tuple(moments(ROWS.unpack(f.read(ROWS.size))))
                if raw not in maps:continue
                target,basis=maps[raw];canonical=WORDS.pack(*target)
                if canonical not in prior and canonical not in anchors:continue
                verified_map(raw,target,basis)
                stored=db.execute("SELECT canonical FROM maps WHERE raw=?",(WORDS.pack(*raw),)).fetchone()
                if stored:
                    assert stored[0]==canonical
                else:
                    db.execute("INSERT INTO maps VALUES(?,?,?,?)",(WORDS.pack(*raw),canonical,BASIS.pack(*basis),"verified_known_output_basis"))
                    inserted+=1
                matched+=1
            total=db.execute("SELECT count(*) FROM maps").fetchone()[0]
        (directory/"known-bases-prior-warm.json").write_bytes((base/"warm-start.json").read_bytes())
        atomic_json(directory/"warm-start.json",dict(earlier,exact_tensor_maps=total,initial_database_sha256=sha(directory/"resolutions.sqlite"),
                    known_bases_receipt=str(source.resolve().relative_to(ROOT)),known_bases_receipt_sha256=sha(source),
                    before_known_bases_sha256=sha(base/"warm-start.json"),additional_known_basis_maps=inserted,matching_ordinals=matched))
        directory.rename(destination)


if __name__=="__main__":
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("registrations",type=Path,nargs="*")
    p.add_argument("--packet",action="append",nargs=2,default=[],metavar=("FRESH_QUERIES","SHA256"))
    p.add_argument("--workers",type=int,choices=range(1,5),default=4)
    collect(p.parse_args())
