"""Replay retained prefix, source receipts and recovery closure in an assembled workspace.

This checks complete source coverage and retained census composition. It does
not claim to repeat every large native enumeration. Original mathematical and
finite-census premises remain those of the Figshare v1 release.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

CHECKOUT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workspace', type=Path)
    p.add_argument('--output-directory', required=True, type=Path)
    p.add_argument('--skip-prefix-replay', action='store_true', help='Reduced audit, explicitly not complete coverage replay')
    a = p.parse_args()
    root = a.workspace.resolve()
    out = a.output_directory.resolve()
    if out.exists():
        raise ValueError('Audit output directory must be new')
    out.mkdir(parents=True)
    research = root / 'research'
    if not (root / 'ASSEMBLY.json').is_file():
        raise ValueError('Use the checked delivery assembler first')
    # Authenticate the imported verifier/source closure again, even if the
    # workspace was modified after successful assembly. The trusted manifests
    # are read beside this release script, not taken from the target workspace.
    package = json.loads((CHECKOUT / 'compressed/ASSETS.json').read_bytes())
    assembly = json.loads((root / 'ASSEMBLY.json').read_bytes())
    if (assembly.get('schema') != 'compressed-v2-assembled-workspace-v1'
            or assembly.get('status') != 'PASS'
            or assembly['asset_sha256'] != package['asset']['sha256']
            or assembly['asset_manifest_sha256'] != digest(CHECKOUT / 'compressed/ASSETS.json')):
        raise ValueError('Incorrect assembly identity')
    for row in package['members']:
        path = root / row['path']
        if path.is_symlink() or path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
            raise ValueError('Changed evidence/source member: ' + row['path'])
    for base, manifest in ((root / 'data', CHECKOUT / 'compressed/figshare-v1-manifest.json'),
                           (root / 'code', CHECKOUT / 'MANIFEST.json')):
        if (base / 'MANIFEST.json').read_bytes() != manifest.read_bytes():
            raise ValueError('Different assembled input manifest')
        for row in json.loads(manifest.read_bytes())['files']:
            path = base / row['path']
            if path.is_symlink() or path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
                raise ValueError('Changed assembled input: ' + str(path))
    sys.path[:0] = [str(research / p) for p in ('verification', 'coverage', 'campaign')]
    steps = {}
    if not a.skip_prefix_replay:
        m = load('prefix48_release_audit', research / 'coverage/audit_through48.py')
        steps['through48'] = m.verify(research / 'results/engaging/through48-inputs.tar.xz')
        m = load('length50_release_audit', research / 'verification/audit_length50.py')
        steps['through50'] = m.audit()
    m = load('native_release_inventory', research / 'verification/raw_inventory.py')
    steps['native_originals'] = m.inventory()
    if steps['native_originals']['outstanding_by_job']:
        raise ValueError('Missing native receipt authority')
    m = load('wave_release_jobs', research / 'verification/audit_wave_jobs.py')
    # Identical bytes formerly read with git show; no historical Git checkout needed.
    def blob(commit, path):
        if len(commit) != 40 or any(c not in '0123456789abcdef' for c in commit):
            raise ValueError('Invalid historical commit')
        rel = Path(path)
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Unsafe historical source path')
        return (root / 'source-history' / commit / rel).read_bytes()
    m.blob = blob
    steps['source_jobs'] = m.audit()
    ledger, inventory = out / 'through54.json', out / 'through54_audit.json'
    subprocess.run([sys.executable, '-B', str(research / 'verification/recovery_archives.py'), str(inventory),
                    '--ledger', str(ledger), '--prefix', str(research / 'coverage/through50.json'),
                    '--cutoff', '54', '--require-all', '--replay', str(research / 'coverage/through54_audit.json')], check=True)
    if digest(ledger) != digest(research / 'coverage/through54.json'):
        raise ValueError('Full reconstructed ledger mismatch')
    exported = out / 'frontier-through54.json'
    subprocess.run([sys.executable, '-B', str(research / 'verification/export_frontier.py'), str(ledger),
                    str(research / 'coverage/through54_witnesses.json'), str(exported)], check=True)
    expected = root / 'code/compressed/data/frontier-through54.json'
    if exported.read_bytes() != expected.read_bytes():
        raise ValueError('The independently re-exported catalogue differs')
    for name, data in steps.items():
        (out / (name + '.json')).write_text(json.dumps(data, indent=2) + '\n')
    report = dict(schema='compressed-v2-retained-coverage-replay-v1', status='PASS',
                  complete_retained_coverage_replay=not a.skip_prefix_replay,
                  scope=__doc__, maximum_length=54, protocols=120, outputs=62,
                  recovered_packages=json.loads(inventory.read_bytes())['bound_packages'],
                  remaining_parents=json.loads(ledger.read_bytes())['remaining_parents'],
                  asset_sha256=json.loads((root / 'ASSEMBLY.json').read_bytes())['asset_sha256'],
                  replay_source_sha256=digest(Path(__file__)),
                  assembly_sha256=digest(root / 'ASSEMBLY.json'),
                  files={p.name: digest(p) for p in sorted(out.iterdir()) if p.is_file()})
    (out / 'audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
