"""Resolve q11 fallback records when a complete audited normalization campaign publishes its groups."""
import argparse
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from resolve import GROUP_SCHEMAS, HERE, ROOT, read, sha

PUBLISHER_MANIFEST_PIN = "1db3ef5e3cfda520e7986f176064d5ce518ca029caf0e2aa183dad16d7a1966c"
FARM_IMPORTER_PIN = "3d0880df80f2afab9770f1eec1b57a5ccfc511393d48975296be9deea3304a91"
KNOWN_BASIS_PIN = "b7f8b3573a51500d22de3d9c1855976708745a3a1b348570655664f49782576c"


def seed_available(groups, pin, physical, source_pins, cache, direct_job):
    from reuse_maps import seed
    if direct_job:
        registration, expected = direct_job
        assert sha(Path(registration)) == expected
        job = read(Path(registration))
        assert job["stage"] == "fallback11-graphs-" + job["manifest_sha256"][:16]
        local = ROOT/"results/perlmutter"/job["stage"]
        if (local/"availability.json").is_file():
            from seed_graphs import augment
            authority = read(local/"availability.json")
            assert authority["status"] == "PASS" and authority["registration_sha256"] == expected
            assert authority["manifest_sha256"] == job["manifest_sha256"]
            with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
                base = Path(tmp)/"earlier"
                seed(groups,pin,physical,source_pins,base)
                return augment(groups,pin,physical,base,cache,ROOT/"staging"/job["stage"],
                               job["manifest_sha256"],local/"graphs.json",authority["graphs_sha256"])
    return seed(groups,pin,physical,source_pins,cache)


def seed_with_farm(groups, pin, physical, source_pins, cache, direct_job, handoff):
    if handoff is None or not handoff.is_file():
        return seed_available(groups,pin,physical,source_pins,cache,direct_job)
    assert sha(HERE/"graph_farm_v2/admit.py") == FARM_IMPORTER_PIN
    from graph_farm_v2.admit import augment
    snapshot = handoff.read_bytes()
    batch_list = json.loads(snapshot)
    assert batch_list["schema"] == "d2-q11-farm-positive-handoff-v1"
    batches = batch_list["batches"]
    if not batches:
        return seed_available(groups,pin,physical,source_pins,cache,direct_job)
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        temp = Path(tmp)
        prior = temp/"initial"
        seed_available(groups,pin,physical,source_pins,prior,direct_job)
        history = [(prior/"warm-start.json").read_bytes()]
        for index, batch in enumerate(batches):
            manifest = batch["manifest_sha256"]
            name = batch["stage"]
            assert len(manifest) == 64 and name == "q11-graph-farm-v2-" + manifest[:16]
            registration = ROOT/"cluster"/(name+"-regular.json")
            assert sha(registration) == batch["registration_sha256"]
            job = read(registration)
            assert (job["schema"],job["cluster"],job["snapshot"],job["manifest_sha256"]) == (
                "d2-q11-positive-graph-farm-submission-v2","perlmutter",name,manifest)
            receipt = read(ROOT/"cluster"/f"submission-perlmutter-{job['job_id']}.json")
            assert receipt["snapshot"] == name and receipt["job_id"] == job["job_id"]
            folder = (ROOT/batch["checkpoint_directory"]).resolve()
            assert folder.is_relative_to(ROOT) and sha(folder/"admission.json") == batch["admission_sha256"]
            new = temp/f"farm-{index}"
            augment(groups,pin,physical,prior,new,ROOT/"staging"/name,manifest,folder)
            assert sha(new/"graph-farm-admission.json") == batch["admission_sha256"]
            history.append((new/"warm-start.json").read_bytes())
            prior = new
        (prior/"farm-handoff.json").write_bytes(snapshot)
        for index, report in enumerate(history):
            (prior/f"warm-start-{index:03}.json").write_bytes(report)
        prior.rename(cache)


def seed_complete(groups, pin, physical, source_pins, cache, direct_job, farm, known):
    if known is None or not known.exists():
        return seed_with_farm(groups,pin,physical,source_pins,cache,direct_job,farm)
    assert sha(HERE/"known_bases.py") == KNOWN_BASIS_PIN
    from known_bases import augment
    packed = known.read_bytes()
    selection = json.loads(packed)
    if selection["schema"] == "d2-known-q11-basis-handoff-v1":
        records = [selection]
    else:
        assert selection["schema"] == "d2-known-q11-basis-handoff-v2"
        records = selection["sources"]
    assert records and len({r["sha256"] for r in records}) == len(records)
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        base = Path(tmp)/"original"
        seed_with_farm(groups,pin,physical,source_pins,base,direct_job,farm)
        for i, record in enumerate(records):
            source = (ROOT/record["source"]).resolve()
            assert source.is_relative_to(ROOT) and sha(source) == record["sha256"]
            new = Path(tmp)/f"known-{i:03}"
            augment(groups,pin,physical,base,new,source)
            (new/f"known-warm-{i:03}.json").write_bytes((new/"warm-start.json").read_bytes())
            base = new
        (base/"known-handoff.json").write_bytes(packed)
        base.rename(cache)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scope",choices=["cohort","full"])
    p.add_argument("--watch",action="store_true")
    p.add_argument("--reuse-verified-maps",action="store_true",
                   help="Reuse exact positive bases from independently published earlier q11 subsets.")
    p.add_argument("--precompute-workers",type=int,choices=range(1,5),
                   help="Precompute missing positive maps in up to four independent spectrum tasks.")
    p.add_argument("--direct-job",nargs=2,metavar=("REGISTRATION","SHA256"),
                   help="Include a verified Perlmutter graph batch if it is available when the domain opens.")
    p.add_argument("--farm-handoff",type=Path,help="Read available verified positive graph snapshots when constructing the full warm database.")
    p.add_argument("--known-bases",type=Path,help="Import exact basis maps to already certified, locally present outputs.")
    p.add_argument("--parallel-publish-workers",type=int,choices=range(1,5),
                   help="Use the independently reviewed parallel publisher with this many graph workers.")
    a = p.parse_args()
    partial = a.scope == "cohort"
    campaign = ROOT / "results" / ("unit30-q11-cohort-a985d61b18e4e02b" if partial else "unit30-q11-complete-normalization")
    physical = ROOT / "data" / ("unit30-q11-positive-cohort" if partial else "unit30-q11-complete") / "q11-logical-u32be.bin"
    groups = campaign / "groups/groups.json"
    with (ROOT/"cluster"/f"q11-fallback-{a.scope}.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while not groups.is_file():
            if not a.watch:
                raise FileNotFoundError(groups)
            time.sleep(45)
        record = read(groups)
        assert record["schema"] in GROUP_SCHEMAS and record["complete_for_normalization_domain"]
        assert (record["n"],record["k"]) == (30,11) and record["complete_physical_domain"] == (not partial)
        if partial:
            assert record["records"] == 23391008
            assert record["physical_ordinal_scope"]["input_sha256"] == "8dcc122dbf28cbace643c28efe66d6646a376c0afae96ae41c1c10fe6031f1fa"
        else:
            full = ROOT/"results/unit30-q11-complete"
            authority = read(full/"availability.json")
            assert authority["status"] == "PASS" and sha(full/"ancestry-audit.json") == authority["files"]["ancestry-audit.json"]
            ancestry = read(full/"ancestry-audit.json")
            assert ancestry["status"] == "PASS" and ancestry["complete_projective_unit_sector"]
            assert ancestry["range_ids"] == list(range(7529)) and ancestry["unique"] == record["records"]
        pin = sha(groups)
        cache = campaign/"fallback-maps"
        output = campaign/"fallback"
        options = ["--groups",str(groups),"--expected-sha256",pin,str(physical)]
        if not (output/"resolution.json").is_file():
            if a.reuse_verified_maps and not cache.exists():
                control = ROOT/"verification/unit_native_output/early28-fallback-control/fallback/resolution.json"
                source_pins = []
                if control.is_file():
                    source_pins.append((control,"675c374323996b4a1ea17415d0d8428b9bb21016399eb8b6fac612bb6858b8fe"))
                cohort = ROOT/"results/unit30-q11-cohort-a985d61b18e4e02b"
                previous = cohort/"fallback/resolution.json"
                if not partial and previous.is_file():
                    earlier = read(previous)
                    assert earlier["groups_sha256"] == sha(cohort/"groups/groups.json")
                    assert earlier["physical_domain"]["input_sha256"] == "8dcc122dbf28cbace643c28efe66d6646a376c0afae96ae41c1c10fe6031f1fa"
                    source_pins.append((previous,sha(previous)))
                if source_pins:
                    seed_complete(groups,pin,physical,source_pins,cache,a.direct_job,a.farm_handoff,a.known_bases)
            if (cache/"warm-start.json").is_file():
                warm = read(cache/"warm-start.json")
                assert warm["target_groups_sha256"] == pin and warm["physical_sha256"] == record["physical_ordinal_scope"]["input_sha256"]
            if a.precompute_workers and not (cache/"resolved.json").is_file() and (
                    (cache/"parallel-inputs.json").is_file() or not (cache/"inputs.json").is_file()):
                subprocess.run([sys.executable,"-B",str(HERE/"preseed_parallel.py"),str(groups),str(physical),str(cache),
                                "--groups-sha256",pin,"--workers",str(a.precompute_workers)],check=True)
            subprocess.run([sys.executable,"-B",str(HERE/"resolve.py"),*options,str(cache)],check=True)
            if a.parallel_publish_workers:
                manifest = HERE/"parallel-publisher-source-manifest-v2.json"
                assert sha(manifest) == PUBLISHER_MANIFEST_PIN
                subprocess.run([sys.executable,"-B",str(HERE/"publish_parallel_v2.py"),*options,str(cache),str(output),
                                "--publisher-manifest",str(manifest),"--publisher-manifest-sha256",PUBLISHER_MANIFEST_PIN,
                                "--workers",str(a.parallel_publish_workers)],check=True)
            else:
                subprocess.run([sys.executable,"-B",str(HERE/"publish.py"),*options,str(cache),str(output)],check=True)
        result = read(output/"resolution.json")
        assert result["groups_sha256"] == pin and result["complete_for_unsupported_domain"]
        assert result["unsupported_physical"] == record["unsupported"] and result["physical_domain"] == record["physical_ordinal_scope"]
        assert sha(output/result["records"]["file"]) == result["records"]["sha256"]
        print(json.dumps(dict(scope=a.scope,receipt=str(output/"resolution.json"),
                              sha256=sha(output/"resolution.json"),classes=result["records"]["classes"])),flush=True)


if __name__=="__main__":
    main()
