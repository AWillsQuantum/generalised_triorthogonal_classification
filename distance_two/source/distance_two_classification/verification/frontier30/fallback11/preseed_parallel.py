"""Compute positive q11 basis maps concurrently before the frozen complete-domain replay."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import fcntl
import json
from pathlib import Path
import sqlite3
import subprocess
from threading import Lock

from resolve import BASIS,GROUP_SCHEMAS,HERE,PRIOR,PRIOR_SHA,ROOT,ROWS,WORDS
from resolve import atomic_json,image,label,moments,rank,read,sha,spectrum,supported_indices


def preseed(groups,group_pin,physical,cache,workers,legacy_seconds=300):
    assert __debug__ and 1 <= workers <= 4 and legacy_seconds > 0
    proof = read(groups)
    assert sha(groups) == group_pin and proof["schema"] in GROUP_SCHEMAS
    assert proof["complete_for_normalization_domain"] and (proof["n"],proof["k"]) == (30,11)
    physical_pin = proof["physical_ordinal_scope"]["input_sha256"]
    assert sha(physical) == physical_pin and physical.stat().st_size == ROWS.size*proof["records"]
    assert sha(PRIOR) == PRIOR_SHA
    previous = read(PRIOR)["classes"]
    prior = {WORDS.pack(*r["output_words"]) for name,r in previous.items() if name.startswith("fallback-")}
    assert len(prior) == 43
    compare = HERE/"build/compare"
    legacy = ROOT/"baseline/length30_31/build-local/tensor-worker-length31"
    for exe in (compare,legacy):
        assert sha(exe) == read(exe.with_suffix(".build.json"))["binary_sha256"]
    inputs = dict(groups_sha256=group_pin,physical_sha256=physical_pin,prior_sha256=PRIOR_SHA,
                  driver_sha256=sha(Path(__file__)),algebra_sha256=sha(ROOT/"verification/unit_mid/output/algebra.py"),
                  resolver_sha256=sha(HERE/"resolve.py"),solver_sha256=sha(compare),graph_sha256=sha(legacy))
    cache.mkdir(exist_ok=True,parents=True)
    signature = cache/"parallel-inputs.json"
    if signature.exists():
        assert read(signature) == inputs
    else:
        assert not (cache/"inputs.json").exists() and not (cache/"resolved.json").exists()
        if (cache/"resolutions.sqlite").is_file():
            warm = read(cache/"warm-start.json")
            assert warm["target_groups_sha256"] == group_pin and warm["physical_sha256"] == physical_pin
            assert warm["initial_database_sha256"] == sha(cache/"resolutions.sqlite")
        atomic_json(signature,inputs)
    need = defaultdict(list)
    with closing(sqlite3.connect(cache/"resolutions.sqlite",check_same_thread=False)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS maps(raw BLOB PRIMARY KEY,canonical BLOB NOT NULL,basis BLOB NOT NULL,
                                            method TEXT NOT NULL) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS anchors(canonical BLOB PRIMARY KEY,ordinal INTEGER NOT NULL,
                                               result TEXT NOT NULL) WITHOUT ROWID;
        """)
        known = prior | {x for x, in db.execute("SELECT canonical FROM anchors")}
        refs = defaultdict(list)
        for c in sorted(known):
            refs[spectrum(WORDS.unpack(c))].append(c)
        unique = set()
        ordinals = 0
        with physical.open("rb") as stream:
            for index in supported_indices(groups):
                ordinals += 1
                stream.seek(ROWS.size*index)
                rows = ROWS.unpack(stream.read(ROWS.size))
                raw = WORDS.pack(*moments(rows))
                if raw in unique:
                    continue
                unique.add(raw)
                saved = db.execute("SELECT canonical,basis FROM maps WHERE raw=?",(raw,)).fetchone()
                if saved:
                    c,b = saved
                    assert c in known and image(11,WORDS.unpack(raw),BASIS.unpack(b)) == list(WORDS.unpack(c))
                else:
                    need[spectrum(WORDS.unpack(raw))].append((index,raw,rows))
        assert ordinals == proof["unsupported"]
        write_lock = Lock()

        def solve_bucket(task):
            sig,items = task
            candidates = list(refs[sig])
            for index,raw,rows in items:
                words = WORDS.unpack(raw)
                graph = None
                for candidate in candidates:
                    line = " ".join(map(str,[*words,*WORDS.unpack(candidate)]))+"\n"
                    search = json.loads(subprocess.check_output([str(compare),"1500"],input=line,text=True))
                    if search["status"] == "matched":
                        target,basis,method = candidate,search["basis"],"parallel_explicit_basis"
                        break
                else:
                    graph = json.loads(subprocess.check_output([str(legacy),"--witness","11",*map(str,rows)],
                                                               text=True,timeout=legacy_seconds))
                    assert graph["intrinsic_k"] == 11 and graph["canonicalization"] == "pairing-product-graph-v1"
                    target = WORDS.pack(*graph["output_words"])
                    basis,method = graph["witness"]["basis_in_logical_rows"],"parallel_checked_pairing_graph"
                    if target not in candidates:
                        assert spectrum(WORDS.unpack(target)) == sig
                        candidates.append(target)
                assert rank(basis) == 11 and image(11,words,basis) == list(WORDS.unpack(target))
                with write_lock, db:
                    if graph is not None and target not in prior:
                        db.execute("INSERT INTO anchors VALUES(?,?,?) ON CONFLICT(canonical) DO UPDATE "
                                   "SET ordinal=excluded.ordinal,result=excluded.result WHERE excluded.ordinal<anchors.ordinal",
                                   (target,index,json.dumps(graph)))
                    db.execute("INSERT INTO maps VALUES(?,?,?,?)",(raw,target,BASIS.pack(*basis),method))

        # Each bucket is independent. Splitting a large one can rediscover an anchor;
        # full canonical words and its physical graph witness reconcile the duplicate.
        jobs = [(sig,items[start:start+48]) for sig,items in need.items() for start in range(0,len(items),48)]
        jobs.sort(key=lambda job:(-len(job[1]),job[1][0][0]))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for _ in pool.map(solve_bucket,jobs):
                pass
        assert db.execute("SELECT count(*) FROM maps").fetchone()[0] == len(unique)
        anchors = db.execute("SELECT count(*) FROM anchors").fetchone()[0]
    result = dict(status="PASS",schema="d2-q11-parallel-positive-precomputation-v1",inputs=inputs,
                  unsupported_ordinals=ordinals,unique_raw_tensors=len(unique),graph_anchors=anchors,
                  workers=workers,spectrum_batches=len(jobs),database_sha256=sha(cache/"resolutions.sqlite"),
                  scope="Positive exact maps and original direct graph anchors; complete-domain resolution and independent publication follow.")
    atomic_json(cache/"parallel-preseed.json",result)
    return result


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups",type=Path)
    p.add_argument("physical",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("--groups-sha256",required=True)
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--legacy-seconds",type=int,default=300)
    a=p.parse_args()
    a.cache.mkdir(exist_ok=True,parents=True)
    with (a.cache/"resolve.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        result=preseed(a.groups,a.groups_sha256,a.physical,a.cache,a.workers,a.legacy_seconds)
    print(json.dumps(result),flush=True)
