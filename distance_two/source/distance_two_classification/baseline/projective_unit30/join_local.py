"""Join immutable cross-cluster native evidence using verified local hard links."""
import hashlib
import json
import os
from pathlib import Path


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    here = Path(__file__).resolve().parent
    base = here.parents[1]
    name = 'projective-unit30-ranges-4baaa3efff5019db'
    target = base/'results/perlmutter'/name
    report = here/'local-union-transfer.json'
    if report.exists():
        raise ValueError('Use the existing immutable transfer receipt')
    expected = {}
    linked = existing = 0
    bindings = {}
    for site, suffix in [('engaging', '01'), ('perlmutter', '23')]:
        manifest = here/f'transfer-{site}-{suffix}.json'
        digest = sha(manifest)
        restoration = base/'transfers'/('unit30-native-'+digest[:16])/'local-restore.json'
        proof = json.loads(restoration.read_bytes())
        if proof['manifest_sha256'] != digest:
            raise ValueError('Unverified restoration')
        data = json.loads(manifest.read_bytes())
        source = base/'results'/site/name
        for item in data['archive_files']:
            relative = item['file']
            if relative in expected:
                raise ValueError('Overlapping assigned native lanes')
            expected[relative] = item['sha256']
            origin = source/relative
            destination = target/relative
            if sha(origin) != item['sha256']:
                raise ValueError('Changed original native evidence')
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                if sha(destination) != item['sha256']:
                    raise ValueError('Conflicting destination')
                existing += 1
            else:
                os.link(origin, destination)
                linked += 1
        bindings[manifest.name] = dict(manifest_sha256=digest, restoration_sha256=sha(restoration))
    actual = {str(p.relative_to(target)) for p in (target/'q12-parts').glob('*') if not p.name.startswith('.')}
    if actual != set(expected):
        raise ValueError('Native union has missing or additional files')
    result = dict(schema='d2-local-native-union-transfer-v1', sources=bindings, files=len(expected),
                  linked=linked, already_present=existing, source_sha256=sha(Path(__file__).resolve()),
                  campaign=str(target.relative_to(base)), scientific_scope='Transfer integrity only; final child union and ancestry remain separate')
    with report.open('x') as output:
        output.write(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
