"""Project the nested q11 cohort and prepare its lossless transfer to the laptop on Engaging."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def run(script,*args):
    subprocess.run([sys.executable,"-B",str(script),*map(str,args)],check=True)


def main():
    stage,old,parts,archive,codec = map(Path,sys.argv[1:])
    source = read(stage/"source.json")
    canonical = Path(source["union_dir"])
    assert __debug__ and source["status"] == "PASS" and source["site"] == "engaging"
    pins = source["files"]
    for name in ("manifest.json","independent.json","ranks.bin"):
        assert sha(canonical/name) == pins[name]
    ancestry = Path(source["ancestry"])
    assert sha(ancestry) == pins["ancestry.json"]
    proof = read(ancestry)
    manifest = read(canonical/"manifest.json")
    old_manifest = read(old/"manifest.json")
    assert sha(old/"manifest.json") == (stage/"old-manifest.sha256").read_text().strip()
    assert proof["status"] == "PASS" and proof["complete_projective_unit_sector"] is False
    assert (proof["n"],proof["k"]) == (30,11) and len(proof["range_ids"]) == 544
    assert len(set(proof["range_ids"])) == 544 and set(old_manifest["range_ids"]) < set(proof["range_ids"])
    assert manifest["range_ids"] == proof["range_ids"] and manifest["coverage"] == "partial_original_native_range_union"
    assert manifest["unique"] == proof["unique"] and manifest["union_sha256"] == proof["union_sha256"] == pins["union.bin"]
    assert manifest["ranks_sha256"] == proof["ranks_sha256"] == pins["ranks.bin"]
    assert proof["union_manifest_sha256"] == pins["manifest.json"]

    def project():
        if not (parts/"partition.json").is_file():
            run(stage/"partition_compact.py",canonical,parts,"--covered-cohort",old)
        if not (parts/"independent-partition.json").is_file():
            run(stage/"audit_partition.py",canonical,parts,"--covered-cohort",old)
        part = read(parts/"partition.json")
        assert part["source"]["union_sha256"] == pins["union.bin"]
        assert part["excluded_cohort"]["manifest_sha256"] == sha(old/"manifest.json")
        assert read(parts/"independent-partition.json")["partition_sha256"] == sha(parts/"partition.json")
        (parts/"admission.tmp").write_text(sha(parts/"independent-partition.json")+"\n")
        (parts/"admission.tmp").replace(parts/"admission.sha256")

    def encode():
        release = codec/"production-source-manifest.json"
        assert sha(release) == "005e563742d4e70cfaa8fc0aafc038f62767eeccb0029627fd90864571401c1b"
        for name,pin in read(release)["sources"].items():
            assert sha(codec/name) == pin
        library = archive.parent/(archive.name+"-build")/"shuffle.so"
        run(codec/"build.py",library)
        run(codec/"codec.py","prepare",canonical/"union.bin",archive,"--source-sha256",pins["union.bin"])
        identity = sha(archive/"identity.json")
        run(codec/"codec.py","encode",canonical/"union.bin",archive,"--identity-sha256",identity,"--library",library)
        run(codec/"codec.py","seal",archive,"--identity-sha256",identity,"--library",library)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(f) for f in (project,encode)]
        for future in futures:
            future.result()


if __name__ == "__main__":
    main()
