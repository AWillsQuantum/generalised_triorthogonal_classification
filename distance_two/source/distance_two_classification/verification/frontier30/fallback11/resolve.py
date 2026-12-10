"""Resolve every supplied unsupported physical ordinal to a checked GQ11 canonical form."""
import argparse
from collections import Counter, defaultdict
import fcntl
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "verification/unit_mid/output"))
from algebra import image, rank, tensor

PRIOR = ROOT / "results/unit-mid-q11-v1/identity.json"
PRIOR_SHA = "14af9562fc476da6ec7d3d555d80a807b4bb9216a02fdf1451465f87e227f08d"
WORDS = struct.Struct(">4Q")
BASIS = struct.Struct(">11H")
ROWS = struct.Struct(">11I")
GROUP_SCHEMAS = {"d2-unit-native-output-groups-v1", "d2-unit-native-multiplatform-output-groups-v1"}


def sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def atomic_json(p, record):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    tmp.replace(p)


def label(words):
    return "GQ11_" + "".join(f"{v:016x}" for v in words)


def moments(rows):
    coeffs = []
    for i, row in enumerate(rows):
        coeffs.append(row.bit_count() % 2)
        coeffs.extend((x & row).bit_count() % 2 for x in rows[:i])
        coeffs.extend((x & y & row).bit_count() % 2 for j, x in enumerate(rows[:i]) for y in rows[j+1:i])
    return [sum(b << j for j,b in enumerate(coeffs[i:i+64])) for i in range(0,len(coeffs),64)]


def spectrum(words):
    table = tensor(11, words)
    slices = [[0] * 11]
    counts = [0] * 12
    for v in range(1, 2048):
        bit = v & -v
        row = [a ^ b for a,b in zip(slices[v ^ bit], table[bit.bit_length()-1])]
        slices.append(row)
        counts[rank(row)] += 1
    assert counts[0] == 0 and not any(counts[1::2])
    return tuple(counts)


def supported_indices(group_path):
    group = read(group_path)
    assert group["schema"] in GROUP_SCHEMAS and group["complete_for_normalization_domain"]
    assert (group["n"],group["k"]) == (30,11)
    index_count = record_count = 0
    for n, proof in enumerate(group["range_receipts"]):
        assert n == proof["range_id"]
        leaf = group_path.parent / f"leaf-{n:06d}"
        receipt = read(leaf / "receipt.json")
        assert sha(leaf / "receipt.json") == proof["extraction_receipt_sha256"]
        assert receipt["inputs"]["authority"] == group["authority"]
        stats = receipt["independent"]
        assert stats["first"] == record_count and (stats["n"], stats["k"]) == (30,11)
        ordinals = leaf / "unsupported.bin"
        assert sha(ordinals) == receipt["unsupported_sha256"] and ordinals.stat().st_size == 8*stats["unsupported"]
        last = record_count - 1
        record_count += stats["count"]
        for (i,) in struct.iter_unpack(">Q", ordinals.read_bytes()):
            assert last < i < record_count
            last = i
            yield i
            index_count += 1
    assert index_count == group["unsupported"] and record_count == group["records"]


def resolve(args):
    sample = read(args.tail or args.groups)
    input_pin = sample["physical_input_sha256"] if args.tail else sample["physical_ordinal_scope"]["input_sha256"]
    assert sha(args.physical) == input_pin and sha(PRIOR) == PRIOR_SHA
    if args.tail:
        assert sample["schema"] == "d2-unit11-physically-anchored-unsupported-tail-v1"
        records = {r["physical_index"]:r for r in sample["records"]}
        assert len(records) == len(sample["records"])
    else:
        assert args.physical.stat().st_size == 44*sample["records"]
    source = args.tail or args.groups
    assert sha(source) == args.expected_sha256
    for binary in (args.compare, args.legacy):
        assert sha(binary) == read(binary.with_suffix(".build.json"))["binary_sha256"]
    pins = dict(physical_input=input_pin, source=sha(source), prior=PRIOR_SHA, solver=sha(args.compare),
                original_canonical_worker=sha(args.legacy), driver=sha(Path(__file__)),
                reference_algebra=sha(ROOT/"verification/unit_mid/output/algebra.py"))
    cached = args.out / "inputs.json"
    if cached.exists(): assert read(cached) == pins
    else: atomic_json(cached, pins)

    db = sqlite3.connect(args.out / "resolutions.sqlite")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS maps (
        raw BLOB PRIMARY KEY, canonical BLOB NOT NULL, basis BLOB NOT NULL, method TEXT NOT NULL
    ) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS occurrences (
        ordinal INTEGER PRIMARY KEY, raw BLOB NOT NULL
    );
    CREATE TABLE IF NOT EXISTS anchors (
        canonical BLOB PRIMARY KEY, ordinal INTEGER NOT NULL, result TEXT NOT NULL
    ) WITHOUT ROWID;
    """)
    refs = defaultdict(list)
    previous = read(PRIOR)["classes"]
    known = {tuple(r["output_words"]):r["output_id"] for tag,r in previous.items() if tag.startswith("fallback-")}
    assert len(known) == 43 and all(label(w) == v for w,v in known.items())
    retained = ROOT / "verification/unit_native_output/prior_registry/retained/prior.jsonl"
    assert sha(retained) == read(retained.parent / "manifest.json")["prior_jsonl_sha256"]
    prior_rows = [json.loads(line) for line in retained.read_bytes().splitlines()]
    assert len(prior_rows) == 44707
    bounded_prior_ids = {r["output_id"] for r in prior_rows if r["normalization_tag"].startswith("bounded-")}
    assert set(known.values()) == {r["output_id"] for r in prior_rows if r["normalization_tag"].startswith("fallback-")}
    canonicals = set(known)
    canonicals.update(WORDS.unpack(w) for w, in db.execute("SELECT canonical FROM anchors"))
    for w in sorted(canonicals): refs[spectrum(w)].append(w)
    indices = sorted(records) if args.tail else supported_indices(args.groups)
    matched = Counter()
    start = time.monotonic()
    with args.physical.open("rb") as f:
        for i in indices:
            f.seek(ROWS.size*i)
            rows = ROWS.unpack(f.read(ROWS.size))
            words = moments(rows)
            if args.tail:
                r = records[i]
                assert list(rows) == r["logical_rows"] and words == r["words"] and r["selection"]["status"] == 2
            raw = WORDS.pack(*words)
            found = db.execute("SELECT canonical,basis,method FROM maps WHERE raw=?", (raw,)).fetchone()
            if found:
                canonical, basis, method = found
                target, basis = WORDS.unpack(canonical), BASIS.unpack(basis)
            else:
                sig = spectrum(words)
                target = None
                for candidate in refs[sig]:
                    line = " ".join(map(str, [*words,*candidate])) + "\n"
                    attempt = json.loads(subprocess.check_output([str(args.compare),str(args.search_ms)],input=line,text=True))
                    if attempt["status"] == "matched":
                        basis, target, method = attempt["basis"], candidate, "explicit_prior_or_anchor_basis"
                        break
                if target is None:
                    result = json.loads(subprocess.check_output([str(args.legacy),"--witness","11",*map(str,rows)],
                                                                 text=True,timeout=args.legacy_seconds))
                    assert result["intrinsic_k"] == 11 and result["canonicalization"] == "pairing-product-graph-v1"
                    target, basis = tuple(result["output_words"]), result["witness"]["basis_in_logical_rows"]
                    method = "checked_pairing_graph"
                    if target not in canonicals:
                        assert spectrum(target) == sig and label(target) not in bounded_prior_ids
                        refs[sig].append(target)
                        canonicals.add(target)
                        db.execute("INSERT INTO anchors VALUES(?,?,?)",(WORDS.pack(*target),i,json.dumps(result)))
                assert rank(basis) == 11 and list(target) == image(11, words, basis)
                db.execute("INSERT INTO maps VALUES(?,?,?,?)",(raw, WORDS.pack(*target),BASIS.pack(*basis),method))
            old = db.execute("SELECT raw FROM occurrences WHERE ordinal=?", (i,)).fetchone()
            if old: assert old[0] == raw
            else: db.execute("INSERT INTO occurrences VALUES(?,?)",(i,raw))
            matched[method] += 1
            if sum(matched.values()) % 100 == 0: db.commit()
    db.commit()
    count = db.execute("SELECT count(*) FROM occurrences").fetchone()[0]
    assert count == sum(matched.values()) == (len(records) if args.tail else sample["unsupported"])
    db.close()
    atomic_json(args.out/"resolved.json",dict(status="PASS",inputs=pins,records=count,methods=matched,
                tail_control=bool(args.tail),complete_for_unsupported_domain=False,seconds=time.monotonic()-start))
    print(count,dict(matched),flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--tail",type=Path)
    source.add_argument("--groups",type=Path)
    p.add_argument("--expected-sha256",required=True)
    p.add_argument("--search-ms",type=int,default=1500)
    p.add_argument("--legacy-seconds",type=int,default=300)
    p.add_argument("--compare",type=Path,default=HERE/"build/compare")
    p.add_argument("--legacy",type=Path,default=ROOT/"baseline/length30_31/build-local/tensor-worker-length31")
    p.add_argument("physical",type=Path)
    p.add_argument("out",type=Path)
    args = p.parse_args()
    assert __debug__ and args.search_ms>0 and args.legacy_seconds>0
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/"resolve.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        resolve(args)
