"""Original exact fallback replay with bounded parallel fresh legacy graph checks.

The frozen publish.py remains the scientific reference. Only independent anchor
subprocesses run concurrently; every physical/map/ordinal check is retained.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import concurrent.futures
import hashlib
import os
import signal
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_bytes())


def authenticate(manifest, pin):
    assert sha(manifest) == pin
    release = read(manifest)
    assert release['schema'] == 'd2-unit11-parallel-fallback-publisher-source-v1'
    required = {
        'verification/frontier30/fallback11/publish_parallel_v2.py',
        'verification/frontier30/fallback11/publish.py',
        'verification/frontier30/fallback11/anchor_resource.py',
        'verification/frontier30/fallback11/resolve.py',
        'verification/unit_mid/output/algebra.py',
        'baseline/staged_production/process_control.py',
    }
    assert set(release['source_sha256']) == required
    assert release['original_publisher_sha256'] == release['source_sha256']['verification/frontier30/fallback11/publish.py']
    for name, pin in release['source_sha256'].items():
        assert sha(ROOT / name) == pin
    return release


def stop_group(process):
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass
        if signum == signal.SIGTERM:
            time.sleep(.2)
    process.wait()


def replay_anchors(jobs, args, process_control):
    # At most workers native graphs exist, with per-graph memory reservations.
    # Linux caps virtual address space; Darwin monitors native RSS because its
    # loader reservations cannot be bounded with RLIMIT_AS.
    # Failed calls leave no publication and the immutable resolution DB untouched.
    failed = threading.Event()
    active = {}
    lock = threading.Lock()
    def one(job):
        canonical, index, original, rows = job
        command = [sys.executable, '-B', str(HERE/'anchor_resource.py'),
                   str(args.anchor_memory_mib), str(args.legacy.resolve()),
                   '--witness', '11', *map(str, rows)]
        with lock:
            if failed.is_set():
                raise RuntimeError('Another graph replay failed')
            child = process_control.start(command, separate_group=True, stdin=subprocess.DEVNULL,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            active[child.pid] = child
        try:
            deadline = time.monotonic() + args.legacy_seconds
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, args.legacy_seconds)
                try:
                    stdout, stderr = child.communicate(timeout=min(.25, remaining))
                    break
                except subprocess.TimeoutExpired:
                    if sys.platform == 'darwin':
                        rss = subprocess.run(['/bin/ps', '-o', 'rss=', '-p', str(child.pid)],
                                             text=True, capture_output=True, timeout=5)
                        if rss.stdout.strip():
                            assert int(rss.stdout.strip()) <= args.anchor_memory_mib * 1024, 'Graph RSS exceeded admitted memory'
                        elif child.poll() is None:
                            raise RuntimeError('Unable to monitor live graph RSS')
            assert child.returncode == 0, stderr[-4096:]
            repeated = json.loads(stdout)
            assert repeated['canonicalization'] == original['canonicalization'] == 'pairing-product-graph-v1'
            assert repeated['output_words'] == original['output_words'] == list(WORDS.unpack(canonical))
            return index
        except BaseException:
            failed.set()
            stop_group(child)
            raise
        finally:
            # A successful leader may still own a resistant descendant with
            # redirected stdio. Always clean its entire group before untracking.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            with lock:
                active.pop(child.pid, None)
            process_control.finished(child)
    done = 0
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=args.workers)
    iterator = iter(jobs)
    pending = set()
    try:
        for _ in range(args.workers):
            job = next(iterator, None)
            if job is not None:
                pending.add(executor.submit(one, job))
        while pending:
            ready, pending = concurrent.futures.wait(pending, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in ready:
                future.result()
                done += 1
            for _ in ready:
                job = next(iterator, None)
                if job is not None:
                    pending.add(executor.submit(one, job))
    except BaseException:
        failed.set()
        with lock:
            children = list(active.values())
        for child in children:
            stop_group(child)
        for future in pending:
            future.cancel()
        raise
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
    assert done == len(jobs)
    return done



def physical_coefficients(rows):
    value = bit = 0
    for k, c in enumerate(rows):
        value |= (c.bit_count() & 1) << bit
        bit += 1
        for a in rows[:k]:
            value |= ((a & c).bit_count() & 1) << bit
            bit += 1
        for i in range(k):
            for j in range(i+1,k):
                value |= ((rows[i] & rows[j] & c).bit_count() & 1) << bit
                bit += 1
    return tuple((value >> (64*i)) & ((1<<64)-1) for i in range(4))


def span(basis):
    terms = [0]
    for v in basis:
        terms.extend([x ^ v for x in terms])
    return terms


def required(group_path, group):
    end = 0
    for i, claim in enumerate(group["range_receipts"]):
        root = group_path.parent / f"leaf-{i:06d}"
        assert i == claim["range_id"] and sha(root/"receipt.json") == claim["extraction_receipt_sha256"]
        leaf = read(root/"receipt.json")
        assert leaf["inputs"]["authority"] == group["authority"]
        data = (root/"unsupported.bin").read_bytes()
        assert sha(root/"unsupported.bin") == leaf["unsupported_sha256"]
        stats = leaf["independent"]
        assert stats["first"] == end and len(data) == 8*stats["unsupported"]
        first, end = end, end+stats["count"]
        for j in range(0,len(data),8):
            n = int.from_bytes(data[j:j+8],"big")
            assert first <= n < end
            first = n+1
            yield n
    assert end == group["records"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--groups",type=Path)
    source.add_argument("--tail",type=Path)
    p.add_argument("--expected-sha256",required=True)
    p.add_argument("--legacy",type=Path,default=ROOT/"baseline/length30_31/build-local/tensor-worker-length31")
    p.add_argument("--legacy-seconds",type=int,default=300)
    for arg in ("physical","resolutions","out"):
        p.add_argument(arg,type=Path)
    p.add_argument('--publisher-manifest', type=Path, default=HERE/'parallel-publisher-source-manifest-v2.json')
    p.add_argument('--publisher-manifest-sha256', required=True)
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--anchor-memory-mib', type=int, default=5120)
    p.add_argument('--total-memory-mib', type=int, default=20480)
    a = p.parse_args()
    assert 1 <= a.workers <= 64 and a.anchor_memory_mib >= 1 and a.legacy_seconds > 0
    assert a.workers * a.anchor_memory_mib <= a.total_memory_mib
    release = authenticate(a.publisher_manifest, a.publisher_manifest_sha256)
    global PRIOR, PRIOR_SHA, BASIS, WORDS, ROWS, label
    from resolve import PRIOR, PRIOR_SHA, BASIS, WORDS, ROWS, label
    sys.path.insert(0, str(ROOT/'baseline/staged_production'))
    import process_control
    process_control.install_handlers()
    assert __debug__ and not a.out.exists() and sha(PRIOR) == PRIOR_SHA
    source = a.tail or a.groups
    evidence = read(source)
    assert sha(source) == a.expected_sha256
    pins = read(a.resolutions/"inputs.json")
    run = read(a.resolutions/"resolved.json")
    assert run["status"] == "PASS" and run["inputs"] == pins and run["tail_control"] == bool(a.tail)
    assert sha(a.physical) == pins["physical_input"] and sha(a.legacy) == pins["original_canonical_worker"]
    assert pins["prior"] == PRIOR_SHA and pins["source"] == a.expected_sha256
    if a.tail:
        index_rows = {r["physical_index"]:r for r in evidence["records"]}
        assert len(index_rows) == len(evidence["records"]) and evidence["physical_input_sha256"] == pins["physical_input"]
        audit_file = source.parent/"audit.json"
        assert sha(audit_file) == evidence["independent_tail_audit_sha256"]
        audit = read(audit_file)
        assert audit["independent"]["status"] == "PASS" and audit["independent"]["unsupported"] == len(index_rows)
        fixed = source.parent/"tail.fixed"
        assert sha(fixed) == evidence["normalized_tail_sha256"] and fixed.stat().st_size == 64+80*audit["records"]
        raw = fixed.read_bytes()
        assert raw[:8] == b"D2UNO11\0" and struct.unpack_from(">IIQQII",raw,8) == (30,11,audit["first"],audit["records"],1,80)
        fixed_ids = [int.from_bytes(raw[j:j+8],"big") for j in range(64,len(raw),80) if raw[j+8] == 2]
        assert fixed_ids == sorted(index_rows)
        wanted, count = fixed_ids, len(index_rows)
    else:
        assert evidence["schema"] in {"d2-unit-native-output-groups-v1","d2-unit-native-multiplatform-output-groups-v1"}
        assert evidence["complete_for_normalization_domain"] and (evidence["n"],evidence["k"]) == (30,11)
        assert evidence["physical_ordinal_scope"]["input_sha256"] == pins["physical_input"]
        assert a.physical.stat().st_size == 44*evidence["records"]
        wanted, count = required(source,evidence), evidence["unsupported"]
    db_path = a.resolutions/"resolutions.sqlite"
    db = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro",uri=True)
    prior = {r["output_id"] for t,r in read(PRIOR)["classes"].items() if t.startswith("fallback-")}
    assert len(prior) == 43
    anchors = {w:(i,json.loads(s)) for w,i,s in db.execute("SELECT canonical,ordinal,result FROM anchors")}
    reps, totals = {}, Counter()
    query = """SELECT o.ordinal, o.raw, m.canonical, m.basis
               FROM occurrences o JOIN maps m ON m.raw=o.raw ORDER BY o.ordinal"""
    master = (1<<30)-1
    with a.physical.open("rb") as physical:
        for index,(ordinal,raw,canonical,bits) in zip(wanted,db.execute(query),strict=True):
            assert ordinal == index
            physical.seek(44*index)
            rows = ROWS.unpack(physical.read(44))
            basis = BASIS.unpack(bits)
            assert all(0<v<2048 for v in basis) and len(set(span(basis))) == 2048
            physical_space = span(rows)
            assert len(set(physical_space)) == 2048 and master not in physical_space
            assert len({sum(((v>>j)&1)<<k for k,v in enumerate(rows)) for j in range(30)}) == 30
            assert all((x&y).bit_count()%2 == 0 for x in rows for y in rows)
            assert WORDS.pack(*physical_coefficients(rows)) == raw
            output = physical_coefficients([physical_space[b] for b in basis])
            assert WORDS.pack(*output) == canonical
            name = label(output)
            assert name in prior or canonical in anchors
            if a.tail:
                assert list(rows) == index_rows[index]["logical_rows"] and list(WORDS.unpack(raw)) == index_rows[index]["words"]
            totals[name] += 1
            if name not in reps:
                reps[name] = dict(output_id=name,normalization_tag="fallback-"+name,aliases=[],
                    output_words=output,intrinsic_k=11,k=11,r=1,n=30,N=12,w=12,d_Z=2,
                    witness=dict(physical_index=index,physical_input_sha256=pins["physical_input"],
                                 logical_rows=rows,check_rows=[master],basis_in_logical_rows=basis,
                                 column_order=list(range(1,31)),error_coefficient=435,
                                 width_proof="All 12 rows are available at the final rotation in natural order."))
        assert sum(totals.values()) == count == run["records"]
        jobs = []
        for canonical,(index,original) in anchors.items():
            physical.seek(44*index)
            rows = ROWS.unpack(physical.read(44))
            assert label(WORDS.unpack(canonical)) in reps
            jobs.append((canonical,index,original,rows))
    checked = replay_anchors(jobs,a,process_control)
    assert checked == len(anchors)
    assert db.execute("SELECT count(*) FROM occurrences").fetchone()[0] == count
    db.close()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        dest = Path(tmp) / "out"
        dest.mkdir()
        stream = dest/"fallback.jsonl"
        with stream.open("w") as f:
            for name,row in sorted(reps.items()):
                f.write(json.dumps(dict(row,physical_occurrences=totals[name]),sort_keys=True,separators=(",",":"))+"\n")
        result = dict(status="PASS",schema="d2-unit11-exact-fallback-resolution-v1" if a.groups else "d2-unit11-positive-tail-resolution-v1",
                      groups_sha256=a.expected_sha256 if a.groups else None,
                      physical_domain=evidence.get("physical_ordinal_scope",{"input_sha256":pins["physical_input"]}),
                      unsupported_physical=count,complete_for_unsupported_domain=bool(a.groups),
                      records=dict(file=stream.name,sha256=sha(stream),classes=len(reps)),
                      prior_class_matches=len(set(reps)&prior),new_classes=len(set(reps)-prior),
                      independently_replayed_pairing_graph_anchors=len(anchors),reference_registry_sha256=PRIOR_SHA,
                      input_source_sha256=a.expected_sha256,solver_receipt_sha256=sha(a.resolutions/"resolved.json"),
                      per_ordinal_basis_database_sha256=sha(db_path),per_ordinal_basis_database=str(db_path.resolve().relative_to(ROOT)),
                      verifier_sha256=sha(Path(__file__)),tail_control=bool(a.tail),
                      original_verifier_sha256=release['original_publisher_sha256'],
                      source_sha256=release['source_sha256'],
                      publisher_manifest_sha256=a.publisher_manifest_sha256,
                      parallel_execution=dict(workers=a.workers,anchor_memory_mib=a.anchor_memory_mib,
                          total_memory_mib=a.total_memory_mib,legacy_seconds=a.legacy_seconds,
                          native_worker_sha256=sha(a.legacy),address_space_cap=sys.platform != "darwin",
                          resident_memory_monitor=sys.platform == "darwin",
                          scope='Only independent fresh legacy graph anchor checks are parallel; all original physical and per-ordinal checks retained'))
        (dest/"resolution.json").write_text(json.dumps(result,indent=2)+"\n")
        dest.rename(a.out)
    print(count,len(reps),result["prior_class_matches"],result["new_classes"],flush=True)


if __name__ == "__main__":
    main()
