"""Portable, standard-library reader and integrity checker for the D2 release.

Integrity, physical witness checks, retained completeness evidence and fresh
enumeration are different operations. Reports state exactly which was run.
"""
import argparse
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import sys
import tarfile
import urllib.request

from model import FIELDS, require, validate_cost, verify_explicit

HERE = Path(__file__).resolve().parent
CERTIFICATE_SHA256 = "9f54e7d002c41d4ded24c7a30d43c9e342c948650ddc876c1fe048fcab46d3f3"
EXPECTED = dict(max_input_length=30, exact_distance=2, objectives=["n", "N", "w"],
                output_classes=59345523, pareto_triples=59345665)
DOWNLOAD_PREFIXES = (
    "https://github.com/AWillsQuantum/magic-state-distillation-classification/releases/download/distance-2-v1/",
    "https://github.com/AWillsQuantum/generalised_triorthogonal_classification/releases/download/distance-2-v1/",
)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

def safe_path(root, name):
    require(isinstance(name, str) and name and "\\" not in name, "Invalid relative asset path")
    pure = PurePosixPath(name)
    require(not pure.is_absolute() and ".." not in pure.parts and ":" not in name, "Unsafe asset path")
    target = root.joinpath(*pure.parts)
    require(target.resolve().is_relative_to(root.resolve()), "Asset escapes its data directory")
    return target

def load_manifest(path, expected_hash=None):
    if expected_hash:
        require(digest(path) == expected_hash, "Wrong caller-pinned data manifest")
    elif path.resolve() != (HERE / "data-release.json").resolve():
        raise ValueError("An external manifest requires --manifest-sha256")
    value = json.loads(path.read_bytes())
    require(value.get("schema") == "d2-public-data-release-v1", "Unknown data manifest schema")
    require(value.get("authoritative_certificate_sha256") == CERTIFICATE_SHA256, "Wrong authoritative classification")
    classification = value.get("classification", {})
    require(all(classification.get(k) == v for k, v in EXPECTED.items()), "Changed classification scope/counts")
    files = value.get("files")
    require(isinstance(files, list) and files, "Empty asset manifest")
    seen = set()
    for item in files:
        name = item.get("path")
        safe_path(Path("."), name)
        require(name not in seen, "Duplicate asset path")
        seen.add(name)
        require(type(item.get("bytes")) is int and item["bytes"] >= 0, "Invalid asset size")
        h = item.get("sha256", "")
        require(len(h) == 64 and set(h) <= set("0123456789abcdef"), "Invalid asset digest")
        require(isinstance(item.get("required_for"), list), "Missing asset verification profiles")
    certificate_path = HERE / "provenance" / "certification.json"
    require(digest(certificate_path) == CERTIFICATE_SHA256, "Changed retained authoritative certificate")
    certificate = json.loads(certificate_path.read_bytes())
    table = asset(value, "frontier_table")
    require(table["sha256"] == certificate["files"]["frontier.csv.gz"] and table["bytes"] == 1596049875,
            "Public table is not the original certified compressed CSV")
    by_name = {item["path"]: item for item in files}
    package_names = set()
    for package in value.get("packages", []):
        require(package["name"] not in package_names, "Repeated evidence package")
        package_names.add(package["name"])
        for item in [package["inventory"]] + package["parts"]:
            require(item["path"] in by_name and all(item[key] == by_name[item["path"]][key]
                    for key in ("bytes", "sha256")), "Unbound package file")
    return value

def asset(manifest, role):
    matches = [x for x in manifest["files"] if x.get("role") == role]
    require(len(matches) == 1, "Manifest must identify exactly one " + role)
    return matches[0]

def authenticate(root, item):
    path = safe_path(root, item["path"])
    require(path.is_file(), "Missing asset: " + item["path"])
    require(path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], "Asset changed: " + item["path"])
    return path

def table_rows(path):
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        require(next(reader, None) == list(FIELDS), "Unexpected CSV columns")
        for values in reader:
            require(len(values) == len(FIELDS), "Wrong CSV row width")
            row = dict(zip(FIELDS, values))
            for field in FIELDS[1:]:
                require(row[field].isascii() and row[field].isdigit(), "Invalid integer field")
                row[field] = int(row[field])
            validate_cost(row)
            yield row

def verify_sample():
    metadata = json.loads((HERE / "sample.json").read_bytes())
    source = HERE / "sample.jsonl"
    require(digest(source) == metadata["sha256"] and metadata["authoritative_certificate_sha256"] == CERTIFICATE_SHA256,
            "Changed sample provenance")
    rows = [json.loads(x) for x in source.read_bytes().splitlines()]
    require(len(rows) == metadata["records"] == len(metadata["source_ordinals"]), "Sample count changed")
    require(metadata["scope"] == "Positive witnesses only; not a complete classification.", "Incorrect sample scope")
    results = [verify_explicit(row) for row in rows]
    return dict(status="PASS", operation="sample-physical-and-schedule-check", witnesses=len(results),
                results=results, complete_classification_replayed=False)

def check_package():
    manifest = json.loads((HERE / "PACKAGE.json").read_bytes())
    require(manifest.get("schema") == "d2-github-package-integrity-v1", "Wrong package manifest")
    for item in manifest["files"]:
        authenticate(HERE.parent, item)
    return dict(status="PASS", operation="github-package-integrity", files=len(manifest["files"]))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sample"); sub.add_parser("package-check")
    for name in ("verify", "read", "index", "unpack", "download"):
        p = sub.add_parser(name)
        p.add_argument("--data", type=Path, required=True)
        p.add_argument("--manifest", type=Path, default=HERE / "data-release.json")
        p.add_argument("--manifest-sha256")
        if name in ("verify", "download"):
            p.add_argument("--profile", choices=("table", "witnesses", "proof", "all"), default="table")
            if name == "verify":
                p.add_argument("--scan-table", action="store_true")
        elif name == "read":
            p.add_argument("--output-id")
            p.add_argument("--limit", type=int, default=20)
        elif name == "index":
            p.add_argument("--output", type=Path, required=True)
        else:
            p.add_argument("--workspace", type=Path, required=True)
            p.add_argument("--profile", choices=("witnesses", "proof", "all"), default="witnesses")
    q = sub.add_parser("query")
    q.add_argument("--index", type=Path, required=True)
    q.add_argument("--output-id", required=True)
    args = parser.parse_args()
    if args.command == "sample":
        print(json.dumps(verify_sample(), indent=2)); return
    if args.command == "package-check":
        print(json.dumps(check_package(), indent=2)); return
    if args.command == "query":
        from table_index import query
        for row in query(args.index, args.output_id):
            print(json.dumps(row, separators=(",", ":")))
        return
    manifest = load_manifest(args.manifest, args.manifest_sha256)
    if args.command == "index":
        from table_index import build
        item = asset(manifest, "frontier_table")
        path = safe_path(args.data, item["path"])
        require(path.stat().st_size == item["bytes"], "Wrong index input size")
        print(json.dumps(build(path, args.output, item["sha256"], EXPECTED["pareto_triples"],
                               EXPECTED["output_classes"]), indent=2)); return
    if args.command == "unpack":
        from assets import unpack_package
        require(args.workspace.resolve() != args.data.resolve(), "Keep downloads and assembled workspace separate")
        selected = [p for p in manifest.get("packages", []) if args.profile == "all" or args.profile in p["required_for"]]
        require(selected, "No evidence packages in manifest")
        reports = [unpack_package(args.data, args.workspace, package) for package in selected]
        print(json.dumps(dict(status="PASS", operation="authenticated-data-assembly", packages=reports,
                              complete_classification_recomputed=False), indent=2)); return
    if args.command == "download":
        prefix = manifest["download_prefix"]
        require(prefix in DOWNLOAD_PREFIXES, "Unexpected release download location")
        selected = [x for x in manifest["files"] if args.profile == "all" or args.profile in x["required_for"]]
        require(selected, "No requested release assets")
        for item in selected:
            target = safe_path(args.data, item["path"])
            if target.exists():
                authenticate(args.data, item); continue
            require("/" not in item["path"], "Download asset must be a single filename")
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(target.name + ".partial")
            require(not partial.is_symlink(), "Partial download is a symlink")
            offset = partial.stat().st_size if partial.exists() else 0
            require(offset <= item["bytes"], "Partial download is too large")
            if offset < item["bytes"]:
                request = urllib.request.Request(prefix + item["path"], headers={"Range": "bytes="+str(offset)+"-"} if offset else {})
                with urllib.request.urlopen(request, timeout=60) as response:
                    append = offset > 0 and response.status == 206
                    if append:
                        require(response.headers.get("Content-Range", "").startswith("bytes " + str(offset) + "-"), "Wrong HTTP resume interval")
                    with partial.open("ab" if append else "wb") as out:
                        for block in iter(lambda: response.read(1 << 20), b""):
                            out.write(block)
                            require(out.tell() <= item["bytes"], "Downloaded asset exceeds pinned size")
            require(partial.stat().st_size == item["bytes"] and digest(partial) == item["sha256"], "Downloaded asset failed digest")
            os.link(partial, target); partial.unlink()
            print(json.dumps(dict(downloaded=item["path"], bytes=item["bytes"])), flush=True)
        return
    if args.command == "read":
        require(args.limit > 0, "Limit must be positive")
        path = authenticate(args.data, asset(manifest, "frontier_table"))
        count = 0
        for row in table_rows(path):
            if args.output_id and row["output_id"] != args.output_id:
                continue
            print(json.dumps(row, separators=(",", ":"))); count += 1
            if count >= args.limit:
                break
        return
    selected = [x for x in manifest["files"] if args.profile == "all" or args.profile in x["required_for"]]
    require(selected, "No assets assigned to requested profile")
    for item in selected:
        authenticate(args.data, item)
    report = dict(status="PASS", operation="release-asset-integrity", profile=args.profile,
                  files=len(selected), bytes=sum(x["bytes"] for x in selected),
                  authoritative_certificate_sha256=CERTIFICATE_SHA256,
                  complete_classification_recomputed=False,
                  scope="File integrity against the packaged release manifest; not a fresh completeness proof or enumeration.")
    if args.scan_table:
        item = asset(manifest, "frontier_table")
        path = authenticate(args.data, item)
        rows = sum(1 for _ in table_rows(path))
        require(rows == EXPECTED["pareto_triples"], "Incomplete or extra table rows")
        report["validated_table_rows"] = rows
        report["scope"] += " Every table row's costs and the exact total were additionally checked."
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, json.JSONDecodeError, sqlite3.Error, tarfile.TarError) as error:
        print("Error: " + str(error), file=sys.stderr)
        sys.exit(1)
