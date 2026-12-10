"""Restore a pinned native-evidence archive, verifying every member before publication."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tarfile
import tempfile
import time

import zstandard


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--campaign', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Use a fresh immutable transfer receipt')
    if sha(args.manifest) != args.manifest_sha256 or sha(args.archive) != args.archive_sha256:
        raise ValueError('Wrong caller-pinned transfer evidence')
    manifest = json.loads(args.manifest.read_bytes())
    if manifest['schema'] != 'd2-native-evidence-transfer-v1' or args.campaign.name != manifest['campaign']:
        raise ValueError('Wrong transfer scope')
    expected = {row['file']: row['sha256'] for row in manifest['archive_files']}
    if len(expected) != len(manifest['archive_files']):
        raise ValueError('Duplicate transfer names')
    for name in expected:
        if not re.fullmatch(r'q09-parts/[0-9]{9}-[0-9]{5}\.(jsonl|receipt\.json)', name):
            raise ValueError('Unsupported transfer member')
    args.campaign.mkdir(parents=True, exist_ok=True)
    seen = set()
    restored = skipped = total = 0
    started = time.monotonic()
    with args.archive.open('rb') as source, zstandard.ZstdDecompressor().stream_reader(source) as decoded:
        with tarfile.open(fileobj=decoded, mode='r|') as archive:
            for member in archive:
                name = member.name
                if name not in expected or name in seen or not member.isfile():
                    raise ValueError('Unexpected, duplicate or nonregular archive member')
                target = args.campaign / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_symlink() or not target.resolve().is_relative_to(args.campaign.resolve()):
                    raise ValueError('Unsafe destination')
                body = archive.extractfile(member)
                if body is None:
                    raise ValueError('Missing member payload')
                digest = hashlib.sha256()
                already = target.exists() and sha(target) == expected[name]
                temporary = None
                try:
                    if not already:
                        temporary = tempfile.NamedTemporaryFile(prefix='.restore-', dir=target.parent, delete=False)
                    count = 0
                    while block := body.read(1 << 20):
                        digest.update(block)
                        count += len(block)
                        if temporary is not None:
                            temporary.write(block)
                    if count != member.size or digest.hexdigest() != expected[name]:
                        raise ValueError('Archive member fails pinned content hash')
                    if temporary is not None:
                        temporary.close()
                        Path(temporary.name).replace(target)
                        restored += 1
                    else:
                        skipped += 1
                    total += count
                    seen.add(name)
                finally:
                    if temporary is not None:
                        temporary.close()
                        Path(temporary.name).unlink(missing_ok=True)
                if len(seen) % 1000 == 0:
                    print(json.dumps(dict(verified=len(seen), total=len(expected), bytes=total)), flush=True)
    if seen != set(expected):
        raise ValueError('Archive is incomplete')
    report = dict(schema='d2-native-evidence-restored-v1', manifest_sha256=args.manifest_sha256,
                  archive_sha256=args.archive_sha256, source_sha256=sha(Path(__file__).resolve()),
                  files=len(seen), restored=restored, already_present=skipped, bytes=total,
                  seconds=time.monotonic()-started)
    with args.output.open('x') as output:
        output.write(json.dumps(report, sort_keys=True, indent=2)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
