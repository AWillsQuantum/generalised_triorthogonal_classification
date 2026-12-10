"""Assemble the original sibling source layout in a fresh local directory.

No downloads, cluster access, compilation, enumeration or deletion occur.
Scientific data are supplied separately by the public data-release manifest.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

from release import safe_path
from model import require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

def assemble(destination):
    destination = destination.resolve()
    require(not destination.exists(), "Destination must be new")
    require(not destination.is_relative_to(ROOT) and not ROOT.is_relative_to(destination),
            "Destination must be outside the checkout")
    manifest = json.loads((HERE / "source-manifest.json").read_bytes())
    require(manifest["schema"] == "d2-public-mathematical-source-bundle-v1", "Unknown source manifest")
    files = manifest["files"]
    foundation_manifest = json.loads((ROOT / "MANIFEST.json").read_bytes())
    require(foundation_manifest["schema"] == "triorthogonal-release-file-manifest-v1", "Wrong checkout manifest")
    foundation_pins = {item["path"]: item for item in foundation_manifest["files"]}
    foundation_sources = []
    for name in ("code", "theory", "tests", "data"):
        foundation_sources.extend(source for source in sorted((ROOT / name).rglob("*"))
                                  if source.is_file() and "__pycache__" not in source.parts)
    foundation_sources.extend(ROOT / name for name in ("requirements.txt", "THIRD_PARTY_NOTICES.md", "LICENSE_DATA.md"))
    for source in foundation_sources:
        name = source.relative_to(ROOT).as_posix()
        require(not source.is_symlink() and name in foundation_pins, "Unrecorded foundation source: " + name)
        pin = foundation_pins[name]
        require(source.stat().st_size == pin["bytes"] and sha(source) == pin["sha256"],
                "Changed foundation source: " + name)
    seen = set()
    for item in files:
        require(item["original_path"] not in seen, "Repeated source destination")
        seen.add(item["original_path"])
        source = safe_path(ROOT, item["path"])
        require(source.is_file() and source.stat().st_size == item["bytes"] and sha(source) == item["sha256"],
                "Changed retained source: " + item["path"])
        safe_path(destination, item["original_path"])
    destination.mkdir()
    for item in files:
        target = safe_path(destination, item["original_path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / item["path"], target)
    foundation = destination / "code"
    foundation.mkdir()
    copied = 0
    for source in foundation_sources:
        target = foundation / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied += 1
    receipt = dict(schema="d2-public-source-workspace-v1", status="PASS",
                   source_manifest_sha256=sha(HERE / "source-manifest.json"),
                   foundation_manifest_sha256=sha(ROOT / "MANIFEST.json"),
                   distance_two_and_width_source_files=len(files), foundation_files=copied,
                   scope="Source assembly only. No data asset, enumeration or classification proof was regenerated.")
    (destination / "source-workspace.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    print(json.dumps(assemble(args.destination), indent=2))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        print("Error: " + str(error), file=sys.stderr)
        sys.exit(1)
