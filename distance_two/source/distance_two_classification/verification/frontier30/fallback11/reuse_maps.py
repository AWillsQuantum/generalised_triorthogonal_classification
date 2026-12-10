"""Seed the unchanged q11 resolver with positive basis maps from previously published domains."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile

from resolve import BASIS, GROUP_SCHEMAS, HERE, PRIOR, PRIOR_SHA, ROOT, ROWS, WORDS
from resolve import image, label, moments, rank, read, sha, supported_indices


def published_maps(receipt, pin):
    if sha(receipt) != pin:
        raise ValueError("Changed fallback publication")
    evidence = read(receipt)
    assert evidence["schema"] == "d2-unit11-exact-fallback-resolution-v1"
    assert evidence["status"] == "PASS" and evidence["complete_for_unsupported_domain"]
    assert evidence["verifier_sha256"] == sha(HERE/"publish.py") and evidence["reference_registry_sha256"] == PRIOR_SHA
    db = (ROOT / evidence["per_ordinal_basis_database"]).resolve()
    assert db.is_relative_to(ROOT) and sha(db) == evidence["per_ordinal_basis_database_sha256"]
    solved = db.with_name("resolved.json")
    assert sha(solved) == evidence["solver_receipt_sha256"] and read(solved)["status"] == "PASS"
    public = receipt.parent / evidence["records"]["file"]
    assert sha(public) == evidence["records"]["sha256"]
    names = {json.loads(line)["output_id"] for line in public.read_bytes().splitlines()}
    assert len(names) == evidence["records"]["classes"]
    with closing(sqlite3.connect(f"file:{db}?mode=ro",uri=True)) as conn:
        anchors = {c:json.loads(body) for c,body in conn.execute("SELECT canonical,result FROM anchors")}
        for raw,canonical,basis in conn.execute("SELECT raw,canonical,basis FROM maps ORDER BY raw"):
            words = WORDS.unpack(canonical)
            assert label(words) in names
            exemplar = anchors.get(canonical)
            if exemplar is not None:
                assert exemplar["canonicalization"] == "pairing-product-graph-v1"
                assert exemplar["intrinsic_k"] == 11 and exemplar["output_words"] == list(words)
            yield raw,canonical,basis,exemplar


def seed(group, group_pin, physical, sources, dest):
    assert not dest.exists() and __debug__ and sha(group) == group_pin
    proof = read(group)
    assert proof["schema"] in GROUP_SCHEMAS and proof["complete_for_normalization_domain"]
    assert (proof["n"],proof["k"]) == (30,11) and sha(physical) == proof["physical_ordinal_scope"]["input_sha256"]
    assert physical.stat().st_size == ROWS.size*proof["records"] and sha(PRIOR) == PRIOR_SHA
    prior = {WORDS.pack(*v["output_words"]) for tag,v in read(PRIOR)["classes"].items() if tag.startswith("fallback-")}
    assert len(prior) == 43
    legacy = ROOT/"baseline/length30_31/build-local/tensor-worker-length31"
    assert sha(legacy) == read(legacy.with_suffix(".build.json"))["binary_sha256"]
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp) / "seed"
        work.mkdir()
        with closing(sqlite3.connect(work/"resolutions.sqlite")) as db:
            db.executescript("""
                CREATE TABLE maps(raw BLOB PRIMARY KEY, canonical BLOB NOT NULL, basis BLOB NOT NULL,
                                  method TEXT NOT NULL) WITHOUT ROWID;
                CREATE TABLE anchors(canonical BLOB PRIMARY KEY, ordinal INTEGER NOT NULL,
                                     result TEXT NOT NULL) WITHOUT ROWID;
                CREATE TEMP TABLE candidates(raw BLOB PRIMARY KEY, canonical BLOB NOT NULL,
                                             basis BLOB NOT NULL, graph TEXT) WITHOUT ROWID;
            """)
            for receipt,pin in sources:
                for raw,canon,basis,graph in published_maps(receipt,pin):
                    assert canon in prior or graph is not None
                    previous = db.execute("SELECT canonical FROM candidates WHERE raw=?",(raw,)).fetchone()
                    if previous:
                        assert previous[0] == canon
                    else:
                        db.execute("INSERT INTO candidates VALUES(?,?,?,?)",
                                   (raw,canon,basis,json.dumps(graph) if graph is not None else None))
            seen = matched = 0
            anchors_to_confirm = {}
            with physical.open("rb") as stream:
                for index in supported_indices(group):
                    seen += 1
                    stream.seek(ROWS.size * index)
                    rows = ROWS.unpack(stream.read(ROWS.size))
                    raw = WORDS.pack(*moments(rows))
                    candidate = db.execute("SELECT canonical,basis,graph FROM candidates WHERE raw=?",(raw,)).fetchone()
                    if candidate is None:
                        continue
                    canon,basis,graph = candidate
                    vectors = BASIS.unpack(basis)
                    assert all(0<v<2048 for v in vectors) and rank(vectors) == 11
                    assert image(11,WORDS.unpack(raw),vectors) == list(WORDS.unpack(canon))
                    if canon not in prior:
                        anchors_to_confirm.setdefault(canon,(index,rows))
                    db.execute("INSERT OR IGNORE INTO maps VALUES(?,?,?,?)",(raw,canon,basis,"checked_reused_basis"))
                    matched += 1
            assert seen == proof["unsupported"]
            def confirm(item):
                canon,(ordinal,rows) = item
                graph = json.loads(subprocess.check_output([str(legacy),"--witness","11",*map(str,rows)],
                                                           text=True,timeout=300))
                assert graph["intrinsic_k"] == 11 and graph["canonicalization"] == "pairing-product-graph-v1"
                assert graph["output_words"] == list(WORDS.unpack(canon))
                basis = graph["witness"]["basis_in_logical_rows"]
                assert rank(basis) == 11 and image(11,moments(rows),basis) == graph["output_words"]
                return canon,ordinal,json.dumps(graph)
            # These direct canonical graphs may each occupy multiple GiB.
            with ThreadPoolExecutor(max_workers=2) as pool:
                db.executemany("INSERT INTO anchors VALUES(?,?,?)",pool.map(confirm,anchors_to_confirm.items()))
            db.commit()
            maps, = db.execute("SELECT count(*) FROM maps").fetchone()
            anchors, = db.execute("SELECT count(*) FROM anchors").fetchone()
        report = dict(schema="d2-q11-positive-basis-reuse-v1",status="PASS",sources=[pin for _,pin in sources],
                      target_groups_sha256=group_pin,physical_sha256=proof["physical_ordinal_scope"]["input_sha256"],
                      unsupported_ordinals=seen,matching_ordinals=matched,exact_tensor_maps=maps,
                      new_graph_anchors_for_frozen_replay=anchors,initial_database_sha256=sha(work/"resolutions.sqlite"),
                      scope="Positive warm start only. Complete ordinal membership and every physical map and new graph anchor undergo the original resolver and publisher checks.",
                      driver_sha256=sha(Path(__file__)),target_graph_worker_sha256=sha(legacy))
        (work/"warm-start.json").write_text(json.dumps(report,indent=2)+"\n")
        work.rename(dest)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups",type=Path)
    p.add_argument("physical",type=Path)
    p.add_argument("destination",type=Path)
    p.add_argument("--groups-sha256",required=True)
    p.add_argument("--source",action="append",nargs=2,metavar=("RESOLUTION","SHA256"),required=True)
    a=p.parse_args()
    result=seed(a.groups,a.groups_sha256,a.physical,[(Path(n),pin) for n,pin in a.source],a.destination)
    print(json.dumps(result),flush=True)
