"""Verify the v2 asset and Figshare v1, then create a self-contained replay workspace.

All operations are local. Download the asset named in compressed/ASSETS.json
and every file of the original Figshare v1 record before running this command.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def checked(root, record):
    name = record['path']
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or str(p) != name:
        raise ValueError('Unsafe manifest path')
    path = root / name
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('External or symbolic file')
    if path.stat().st_size != record['bytes'] or digest(path) != record['sha256']:
        raise ValueError('File mismatch: ' + str(path))
    return path


def verify(asset, figshare):
    manifest = json.loads((ROOT / 'compressed/ASSETS.json').read_bytes())
    if manifest['schema'] != 'compressed-footprint-assets-v1':
        raise ValueError('Unknown asset schema')
    if asset.stat().st_size != manifest['asset']['bytes'] or digest(asset) != manifest['asset']['sha256']:
        raise ValueError('Incorrect evidence asset')
    old = json.loads((ROOT / 'compressed/figshare-v1-manifest.json').read_bytes())
    if (figshare / 'MANIFEST.json').read_bytes() != (ROOT / 'compressed/figshare-v1-manifest.json').read_bytes():
        raise ValueError('This command requires the original Figshare v1 manifest')
    for entry in old['files']:
        checked(figshare, entry)
    return manifest, old


def assemble(asset, figshare, target):
    manifest, old = verify(asset, figshare)
    target = target.resolve()
    if target.exists() or target.is_relative_to(ROOT) or target.is_relative_to(figshare.resolve()):
        raise ValueError('Destination must be new and outside the checkout and Figshare directories')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.compressed-assemble-', dir=target.parent) as temporary:
        stage = Path(temporary) / 'workspace'
        stage.mkdir()
        # Copy only release-manifested files, never .git, private notes or local builds.
        release = json.loads((ROOT / 'MANIFEST.json').read_bytes())
        for entry in release['files']:
            src = checked(ROOT, entry)
            dest = stage / 'code' / entry['path']
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        shutil.copyfile(ROOT / 'MANIFEST.json', stage / 'code/MANIFEST.json')
        for entry in [*old['files'], dict(path='MANIFEST.json')]:
            dest = stage / 'data' / entry['path']
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(figshare / entry['path'], dest)
        expected = {r['path']:r for r in manifest['members']}
        if len(expected) != manifest['member_count']:
            raise ValueError('Duplicate asset member')
        seen = set()
        with tarfile.open(asset, 'r|gz') as tar:
            for member in tar:
                name = member.name
                path = PurePosixPath(name)
                if (not member.isfile() or path.is_absolute() or '..' in path.parts
                        or 'private' in path.parts or path.parts[0] not in ('research', 'source-history')
                        or name not in expected or name in seen or member.size != expected[name]['bytes']):
                    raise ValueError('Unsafe, extra or repeated asset member')
                dest = stage / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as source, dest.open('xb') as sink:
                    shutil.copyfileobj(source, sink)
                checked(stage, expected[name])
                seen.add(name)
        if seen != expected.keys():
            raise ValueError('Missing asset member')
        receipt = dict(schema='compressed-v2-assembled-workspace-v1', status='PASS',
                       asset_sha256=manifest['asset']['sha256'], asset_manifest_sha256=digest(ROOT / 'compressed/ASSETS.json'),
                       checkout_manifest_sha256=digest(ROOT / 'MANIFEST.json'),
                       figshare_manifest_sha256=digest(figshare / 'MANIFEST.json'),
                       files=len(release['files']) + len(old['files']) + len(seen) + 2)
        (stage / 'ASSEMBLY.json').write_text(json.dumps(receipt, indent=2) + '\n')
        stage.rename(target)
    return receipt


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('operation', choices=['verify', 'assemble'])
    ap.add_argument('--asset', required=True, type=Path)
    ap.add_argument('--figshare', required=True, type=Path)
    ap.add_argument('--destination', type=Path)
    a = ap.parse_args()
    if a.operation == 'assemble':
        if a.destination is None:
            ap.error('--destination is required for assemble')
        result = assemble(a.asset.resolve(), a.figshare.resolve(), a.destination)
    else:
        manifest, old = verify(a.asset, a.figshare)
        result = dict(status='PASS', asset_sha256=manifest['asset']['sha256'], figshare_files=len(old['files']))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
