"""Authenticated streaming unpacking of the separately released data packages.

Only regular allowlisted files are installed. Completed files can be reused
after interruption; changed existing files are never overwritten.
"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile

from model import require
from release import authenticate, digest, safe_path

class Parts(io.RawIOBase):
    def __init__(self, paths):
        self.paths = iter(paths)
        self.current = None
    def readable(self):
        return True
    def readinto(self, buffer):
        total = 0
        while total < len(buffer):
            if self.current is None:
                path = next(self.paths, None)
                if path is None:
                    break
                self.current = path.open("rb")
            block = self.current.read(len(buffer)-total)
            if not block:
                self.current.close(); self.current = None
                continue
            buffer[total:total+len(block)] = block
            total += len(block)
        return total
    def close(self):
        if self.current:
            self.current.close()
        super().close()

def unpack_package(data, workspace, package):
    inventory_path = authenticate(data, package["inventory"])
    with gzip.open(inventory_path, "rt") as f:
        inventory = json.load(f)
    require(inventory["schema"] == "d2-public-asset-member-inventory-v1"
            and inventory["name"] == package["name"], "Wrong package inventory")
    members = inventory["members"]
    expected = {item["path"]: item for item in members}
    require(len(expected) == len(members) == package["member_count"], "Repeated/incomplete package inventory")
    for name in expected:
        safe_path(workspace, name)
    paths = [authenticate(data, part) for part in package["parts"]]
    stream = io.BufferedReader(Parts(paths), 1 << 20)
    require(package["encoding"] in ("concatenate-parts-then-tar", "concatenate-parts-then-zstd-tar"),
            "Unsupported package encoding")
    if "zstd" in package["encoding"]:
        try:
            import zstandard
        except ImportError as error:
            raise ValueError("Install zstandard from requirements.txt to unpack this package") from error
        decoded = zstandard.ZstdDecompressor().stream_reader(stream)
    else:
        decoded = stream
    seen = set()
    embedded = False
    written = reused = total = 0
    try:
        with tarfile.open(fileobj=decoded, mode="r|") as archive:
            for member in archive:
                require(member.isfile(), "Nonregular archive member")
                incoming = archive.extractfile(member)
                if member.name == package["embedded_inventory"]:
                    require(not embedded and member.size < 128 << 20, "Invalid embedded inventory")
                    body = json.load(incoming)
                    require(body["schema"] == "d2-public-asset-members-v1"
                            and body["name"] == package["name"] and body["members"] == members,
                            "Embedded inventory differs from externally pinned inventory")
                    embedded = True
                    continue
                require(member.name in expected and member.name not in seen, "Unexpected/repeated archive member")
                spec = expected[member.name]
                require(member.size == spec["bytes"], "Archive member length differs")
                target = safe_path(workspace, member.name)
                require(not target.is_symlink(), "Existing member is a symlink")
                existing = target.exists()
                if existing:
                    require(target.is_file() and target.stat().st_size == spec["bytes"]
                            and digest(target) == spec["sha256"], "Changed existing member: " + member.name)
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = None
                out = None
                try:
                    if not existing:
                        fd, name = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".partial", dir=target.parent)
                        temporary = Path(name); out = os.fdopen(fd, "wb")
                    h = hashlib.sha256(); size = 0
                    for block in iter(lambda: incoming.read(1 << 20), b""):
                        h.update(block); size += len(block)
                        if out:
                            out.write(block)
                    if out:
                        out.close(); out = None
                    require(size == spec["bytes"] and h.hexdigest() == spec["sha256"], "Changed archived member")
                    if temporary:
                        os.link(temporary, target)
                    seen.add(member.name); total += size
                    reused += int(existing); written += int(not existing)
                finally:
                    if out:
                        out.close()
                    if temporary:
                        temporary.unlink(missing_ok=True)
        # Consume the compression trailer, even though tar stopped at its end marker.
        while decoded.read(1 << 20):
            pass
    finally:
        decoded.close(); stream.close()
    require(embedded and seen == set(expected) and total == package["unpacked_bytes"], "Incomplete package")
    return dict(name=package["name"], inventory_sha256=package["inventory"]["sha256"],
                files=len(seen), bytes=total, installed=written, reused=reused,
                original_metadata_hashes_preserved_in_inventory=True)
