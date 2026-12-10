"""Package reviewed projective descent sources/evidence and optionally copy them."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
ROOT = D2.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deploy', nargs='*', choices=['engaging', 'perlmutter'], default=[])
    args = parser.parse_args()
    build = json.loads((HERE/'build/worker.build.json').read_bytes())
    names = set(build['inputs']['sources'])
    for name, expected in build['inputs']['sources'].items():
        assert sha(ROOT/name) == expected, name
    files = [*HERE.glob('*.py'), HERE/'worker.cpp', HERE/'cluster.sbatch', HERE/'README.md',
             HERE.parent/'marked_layers/production-source-manifest.json',
             HERE.parent/'selfdual_descent/unit_level.py',
             HERE.parent/'selfdual_descent/catalogues/28.magma',
             HERE.parent/'staged_production/process_control.py',
             HERE/'validation/known-levels.json', HERE/'validation/runtime-v1/audit.json']
    verify = D2/'verification/selfdual_descent'
    files += [verify/name for name in (
        'audit_projective_chain_v2.py', 'audit_actual.py', 'audit.py',
        'PROJECTIVE_DESCENT.md', 'projective-incidence-audit.json',
        'projective-chain28-audit.json', 'projective-chain26-audit.json',
        'full-keys-n28-q13.json', 'full-keys-n28-q12.json',
        'full_flag_keys.cpp', 'full-flag-keys.build.json')]
    seeds = D2/'verification/selfdual-seeds/n28'
    files += [path for path in seeds.rglob('*') if path.is_file()]
    files += [path for path in (HERE/'validation/n28').rglob('*') if path.is_file() and path.suffix != '.lock']
    names.update(str(path.relative_to(ROOT)) for path in files)
    sources = {name: sha(ROOT/name) for name in sorted(names)}
    body = (json.dumps(dict(schema='d2-projective-descent-source-v1', sources=sources), sort_keys=True, indent=2)+'\n').encode()
    manifest = HERE/'production-source-manifest.json'
    if manifest.exists() and manifest.read_bytes() != body:
        raise ValueError('Refusing to replace frozen source manifest')
    manifest.write_bytes(body)
    stem = 'projective-descent-'+hashlib.sha256(body).hexdigest()[:16]
    staging = D2/'staging'
    staging.mkdir(exist_ok=True)
    archive = staging/(stem+'.tar.gz')
    with tarfile.open(archive, 'w:gz') as tar:
        for name in sorted(names):
            if name.startswith('code/'):
                continue  # Pinned upstream checkout is verified again remotely.
            data = (ROOT/name).read_bytes()
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o600
            tar.addfile(info, io.BytesIO(data))
        for name in ('manifest.json', str(manifest.relative_to(ROOT))):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(body), 0o600
            tar.addfile(info, io.BytesIO(body))
    (staging/(stem+'.manifest.json')).write_bytes(body)
    settings = json.loads((D2/'cluster/config.json').read_bytes())['clusters']
    install = '''from pathlib import Path
import hashlib,json,sys,tarfile
base=Path(sys.argv[1]);stem=sys.argv[2];out=base/stem
if not out.exists():
 out.mkdir()
 with tarfile.open(base/(stem+'.tar.gz')) as archive:archive.extractall(out,filter='data')
 (out/'code').symlink_to('../code')
manifest=(out/'manifest.json').read_bytes()
assert hashlib.sha256(manifest).hexdigest()[:16]==stem.rsplit('-',1)[1]
for name,expected in json.loads(manifest)['sources'].items():
 assert hashlib.sha256((out/name).read_bytes()).hexdigest()==expected,name
print(stem,'verified')'''
    for site in args.deploy:
        account, host, socket = (('a_wills', 'orcd-login.mit.edu', 'engaging-a_wills.sock')
                                if site == 'engaging' else ('adam', 'perlmutter.nersc.gov', 'perlmutter-adam.sock'))
        home = settings[site]['home']
        ssh = ['ssh', '-S', str(Path.home()/'.ssh'/socket), '-o', 'BatchMode=yes', '-o', 'ProxyCommand=false']
        remote = account+'@'+host
        subprocess.run(['rsync', '-az', '-e', shlex.join(ssh), str(archive), remote+':'+home+'/source/'], check=True)
        subprocess.run(ssh+[remote, shlex.join([home+'/env/bin/python', '-c', install, home+'/source', stem])], check=True)
    print(json.dumps(dict(snapshot=stem, archive=str(archive), manifest_sha256=hashlib.sha256(body).hexdigest(),
                          archive_sha256=sha(archive), deployed=args.deploy)))


if __name__ == '__main__':
    main()
