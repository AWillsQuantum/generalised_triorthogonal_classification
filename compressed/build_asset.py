"""Maintainer: package exact tracked research evidence and its historical sources."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('research', type=Path)
    p.add_argument('destination', type=Path)
    p.add_argument('--manifest', type=Path, required=True)
    a = p.parse_args()
    root = a.research.resolve()
    if a.destination.exists() or a.manifest.exists():
        raise ValueError('Refusing to replace an existing asset or manifest')
    git = lambda *args: subprocess.check_output(['git', '-C', str(root), *args])
    if git('status', '--porcelain').strip():
        raise ValueError('Research tree must be clean')
    omitted = ['seeds/README.md', 'seeds/fetch_literature.py']
    names = [n for n in git('ls-files', '-z').decode().rstrip('\0').split('\0') if n not in omitted]
    source = json.loads((root / 'results/engaging/source-snapshots.json').read_bytes())
    historic = {}
    for record in source.values():
        commit = record['commit']
        manifest = git('show', f'{commit}:SHA256SUMS')
        if hashlib.sha256(manifest).hexdigest() != record['manifest_sha256']:
            raise ValueError('Historical source manifest mismatch')
        historic[f'source-history/{commit}/SHA256SUMS'] = manifest
        for line in manifest.decode().splitlines():
            digest, name = line.split('  ', 1)
            raw = git('show', f'{commit}:{name}')
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError('Historical source bytes mismatch')
            historic[f'source-history/{commit}/{name}'] = raw
    entries = []
    def add(archive, name, raw):
        q = Path(name)
        if q.is_absolute() or '..' in q.parts or 'private' in q.parts or '.git' in q.parts:
            raise ValueError('Disallowed package member')
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(raw), 0o644, 0
        archive.addfile(info, io.BytesIO(raw))
        entries.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    a.destination.parent.mkdir(parents=True, exist_ok=True)
    with a.destination.open('xb') as out, gzip.GzipFile(filename='', mode='wb', fileobj=out, mtime=0, compresslevel=6) as gz:
        with tarfile.open(fileobj=gz, mode='w|') as tar:
            for name in sorted(names):
                path = root / name
                if path.is_symlink():
                    raise ValueError('Research evidence contains a symlink')
                add(tar, 'research/' + name, path.read_bytes())
            for name, raw in sorted(historic.items()):
                add(tar, name, raw)
    result = dict(schema='compressed-footprint-assets-v1', research_commit=git('rev-parse', 'HEAD').decode().strip(),
                  original_figshare_version=1, original_figshare_doi='10.6084/m9.figshare.33717319.v1',
                  asset=dict(filename=a.destination.name, bytes=a.destination.stat().st_size,
                             sha256=hashlib.file_digest(a.destination.open('rb'), 'sha256').hexdigest(),
                             url='https://github.com/AWillsQuantum/generalised_triorthogonal_classification/releases/download/paper-v2/' + a.destination.name),
                  omitted_optional_files=['research/' + n for n in omitted],
                  omission_scope='Optional historical seed prose and network fetcher only; numerical seed inputs and all source/proof dependencies are retained.',
                  member_count=len(entries), extracted_bytes=sum(e['bytes'] for e in entries), members=entries)
    a.manifest.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'members'}, indent=2))


if __name__ == '__main__':
    main()
