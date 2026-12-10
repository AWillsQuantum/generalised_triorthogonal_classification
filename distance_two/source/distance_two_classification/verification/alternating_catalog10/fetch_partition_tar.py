"""Transport sealed q10 partition results via a strictly checked regular-file tar stream.

The transport receipt is not a scientific completeness certificate. Run the
unchanged collect_partition.py after fetching every part in a staged plan.
"""
import argparse
import base64
import contextlib
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shlex
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

SCHEMA = 'd2-q10-partition-tar-transport-v1'
MAX_MANIFEST = 64 * 1024 * 1024
MAX_FILE = 512 * 1024 * 1024


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def safe(name):
    p = PurePosixPath(name)
    need(isinstance(name, str) and name and not p.is_absolute()
         and str(p) == name and all(x not in ('', '.', '..') for x in p.parts)
         and '\\' not in name and '\x00' not in name, 'Unsafe archive path')
    return p


def regular(root, name):
    path = root
    bits = safe(name).parts
    need(not root.is_symlink() and root.is_dir(), 'Unsafe archive root')
    for j, bit in enumerate(bits):
        path = path / bit
        mode = path.lstat().st_mode
        need(stat.S_ISREG(mode) if j == len(bits)-1 else stat.S_ISDIR(mode),
             'Nonregular file or symlink in archive path: ' + name)
    return path


def read(root, name):
    return json.loads(regular(root, name).read_bytes())


def inspect(root, authority):
    """Recover exactly the selected sealed files; reject incomplete local or remote parts."""
    files = {}
    seals = {}
    def add(name, digest=None):
        p = regular(root, name)
        size = p.stat().st_size
        need(0 <= size <= MAX_FILE, 'Oversized file')
        actual = sha(p)
        need(digest is None or actual == digest, 'Existing seal hash mismatch: ' + name)
        need(name not in files, 'Duplicate sealed path')
        files[name] = dict(sha256=actual, bytes=size)
        return actual
    for idx in authority['parts']:
        prefix = f'part-{idx:05d}/'
        seal = read(root, prefix+'complete.json')
        need(seal['part'] == idx and seal['plan_sha256'] == authority['plan_sha256']
             and seal['partition_sha256'] == authority['partition_sha256'], 'Wrong part seal authority')
        seals[str(idx)] = add(prefix+'complete.json')
        search = read(root, prefix+'scan/search.json')
        add(prefix+'scan/search.json', seal['search_sha256'])
        ident = search['identity']
        config = read(root, prefix+'input/manifest.json')
        add(prefix+'input/manifest.json', ident['package_sha256'])
        need(config['part'] == idx and config['plan_sha256'] == authority['plan_sha256']
             and config['partition_sha256'] == authority['partition_sha256'], 'Wrong input authority')
        need(search['status'] == 'PASS' and search['sample'] == seal['parents']
             and search['resolved'] == seal['hits'] and ident['target_sha256'] == seal['target_sha256'],
             'Search seal census mismatch')
        need(isinstance(config['block'], int) and config['block'] > 0, 'Bad block size')
        starts = list(range(0, seal['parents'], config['block']))
        need(set(search['parts']) == {str(i) for i in starts}, 'Missing or extra sealed block')
        add(prefix+'scan/hits.txt', search['hits_sha256'])
        add(prefix+'scan/restrict-normal-orbits', ident['native_sha256'])
        for first in starts:
            name = prefix+f'scan/hits-{first:08d}.json'
            rec = read(root, name)
            add(name, search['parts'][str(first)])
            need(rec['identity'] == ident and rec['first'] == first, 'Block identity mismatch')
            add(name[:-5]+'.txt', rec['sha256'])
    return dict(schema=SCHEMA, authority=authority, files=files, seals=seals)


def emit(root, authority, output):
    manifest = inspect(root, authority)
    raw = packed(manifest)
    need(len(raw) <= MAX_MANIFEST, 'Oversized manifest')
    with gzip.GzipFile(fileobj=output, mode='wb', compresslevel=1, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode='w|', format=tarfile.USTAR_FORMAT) as archive:
            info = tarfile.TarInfo('transport-manifest.json')
            info.size = len(raw)
            info.mode = 0o600
            archive.addfile(info, io.BytesIO(raw))
            for name, pin in manifest['files'].items():
                p = regular(root, name)
                info = tarfile.TarInfo(name)
                info.size = pin['bytes']
                info.mode = 0o600
                with p.open('rb') as f:
                    need(os.fstat(f.fileno()).st_size == pin['bytes'], 'Source size changed')
                    archive.addfile(info, f)
    return manifest


class DigestReader:
    def __init__(self, stream):
        self.stream, self.digest, self.count = stream, hashlib.sha256(), 0
    def read(self, size=-1):
        data = self.stream.read(size)
        self.digest.update(data)
        self.count += len(data)
        return data


def receive(stream, stage, authority):
    raw = DigestReader(stream)
    actual = {}
    compressed = gzip.GzipFile(fileobj=raw, mode='rb')
    with tarfile.open(fileobj=compressed, mode='r|') as archive:
        first = archive.next()
        need(first is not None and first.name == 'transport-manifest.json' and first.isreg()
             and 0 < first.size <= MAX_MANIFEST, 'Missing regular transport manifest')
        manifest = json.loads(archive.extractfile(first).read())
        need(manifest['schema'] == SCHEMA and manifest['authority'] == authority,
             'Transport authority differs')
        expected = manifest['files']
        need(isinstance(expected, dict) and len(expected) <= 1000000, 'Invalid file manifest')
        for name in expected:
            safe(name)
            need(name != 'transport-manifest.json', 'Reserved manifest name')
        # archive.next() already consumed the manifest; iteration otherwise returns it again.
        while True:
            member = archive.next()
            if member is None:
                break
            safe(member.name)
            need(member.isreg() and member.name in expected and member.name not in actual,
                 'Unexpected, repeated or nonregular tar member')
            pin = expected[member.name]
            need(member.size == pin['bytes'] and 0 <= member.size <= MAX_FILE,
                 'Wrong member size')
            path = stage / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            total = 0
            with archive.extractfile(member) as src, path.open('xb') as dst:
                while block := src.read(1024*1024):
                    dst.write(block)
                    digest.update(block)
                    total += len(block)
            need(total == member.size and digest.hexdigest() == pin['sha256'],
                 'Transport round-trip SHA mismatch')
            actual[member.name] = pin
        need(actual == expected, 'Missing tar members')
    # Drain and validate the gzip CRC/trailer before waiting for the sender.
    while compressed.read(1024*1024):
        pass
    compressed.close()
    need(inspect(stage, authority) == manifest, 'Received scientific seals differ')
    return dict(schema=SCHEMA, status='PASS', authority=authority,
                manifest_sha256=hashlib.sha256(packed(manifest)).hexdigest(),
                files=actual, seals=manifest['seals'], compressed_stream_sha256=raw.digest.hexdigest(),
                compressed_bytes=raw.count, payload_bytes=sum(p['bytes'] for p in actual.values()),
                scope='Lossless transport of selected sealed parts only; scientific collection and global coverage remain separate.')


def terminate(proc):
    # Always kill the original group after TERM, even if its direct child exits.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            pass
        except PermissionError:
            # Darwin may return EPERM for a group containing only the reaped
            # session leader. A live direct child must never bypass cleanup.
            if proc.poll() is None:
                raise
        if sig == signal.SIGTERM:
            time.sleep(.2)


def transfer(command, destination, authority, seconds):
    need(seconds > 0 and not destination.exists(), 'Use a finite deadline and a NEW destination')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with (destination.parent/('.'+destination.name+'.fetch.lock')).open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(not destination.exists(), 'Destination appeared during locking')
        stage = Path(tempfile.mkdtemp(prefix='.'+destination.name+'.unadmitted-', dir=destination.parent))
        begun = time.monotonic()
        with tempfile.TemporaryFile() as errors:
            proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, start_new_session=True)
            cleanup_lock = threading.Lock()
            cleaned = False
            def cleanup():
                nonlocal cleaned
                with cleanup_lock:
                    if not cleaned:
                        terminate(proc)
                        cleaned = True
            timer = threading.Timer(seconds, cleanup)
            timer.start()
            old = {}
            def stopped(*_):
                raise InterruptedError('Tar fetch interrupted')
            for sig in (signal.SIGTERM, signal.SIGINT):
                old[sig] = signal.signal(sig, stopped)
            try:
                report = receive(proc.stdout, stage, authority)
                code = proc.wait(timeout=max(.01, seconds-(time.monotonic()-begun)))
                errors.seek(0)
                need(code == 0, 'Remote pack failed: '+errors.read()[-2000:].decode(errors='replace'))
                report.update(source_sha256=sha(Path(__file__)), seconds=time.monotonic()-begun)
                (stage/'transport-receipt.json').write_bytes(packed(report))
                need(not destination.exists(), 'Destination changed before admission')
                stage.rename(destination)
                return report
            finally:
                timer.cancel()
                cleanup()
                timer.join()
                proc.wait()
                for sig, handler in old.items():
                    signal.signal(sig, handler)
                # Interrupted derived files are preserved under an explicitly unadmitted path.


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='operation', required=True)
    emitp = sub.add_parser('pack')
    emitp.add_argument('root', type=Path)
    emitp.add_argument('authority_json')
    fetch = sub.add_parser('fetch')
    fetch.add_argument('registration', type=Path)
    fetch.add_argument('destination', type=Path)
    fetch.add_argument('--registration-sha256', required=True)
    fetch.add_argument('--parts', help='Optional explicit comma-separated selected subset')
    fetch.add_argument('--seconds', type=float, default=1800)
    fetch.add_argument('--local-root', type=Path, help='Local control instead of SSH')
    a = p.parse_args()
    if a.operation == 'pack':
        emit(a.root, json.loads(a.authority_json), sys.stdout.buffer)
        return
    need(sha(a.registration) == a.registration_sha256, 'Registration pin differs')
    record = json.loads(a.registration.read_bytes())
    d2 = Path(__file__).resolve().parents[2]
    plan = d2/'staging'/record['source']/'plan.json'
    need(sha(plan) == record['plan_sha256'], 'Staged plan differs')
    planbody = json.loads(plan.read_bytes())
    need(sorted(i for lane in planbody['lanes'] for i in lane) == sorted(record['parts'])
         and planbody['partition_sha256'] == record['partition_sha256'], 'Registered partition differs')
    selected = sorted(map(int, a.parts.split(','))) if a.parts else sorted(record['parts'])
    need(selected and len(set(selected)) == len(selected) and set(selected) <= set(record['parts']),
         'Invalid selected parts')
    authority = dict(registration_sha256=a.registration_sha256, plan_sha256=record['plan_sha256'],
                     partition_sha256=record['partition_sha256'], parts=selected)
    if a.local_root:
        command = [sys.executable, '-B', str(Path(__file__).resolve()), 'pack', str(a.local_root), packed(authority).decode()]
    else:
        site = record['site']
        need(site in ('engaging', 'perlmutter'), 'Unsupported site')
        user, host, py = ('a_wills', 'orcd-login.mit.edu', '/home/a_wills/distance_two_classification/env/bin/python') if site == 'engaging' else ('adam', 'perlmutter.nersc.gov', '/global/homes/a/adam/distance_two_classification/env/bin/python')
        source = base64.b64encode(Path(__file__).read_bytes()).decode()
        # Exact local reviewed source executes read-only on the remote host; no installation.
        script = "import base64;exec(compile(base64.b64decode("+repr(source)+"),'fetch_partition_tar.py','exec'))"
        command = ['ssh', '-S', str(Path.home()/'.ssh'/f'{site}-{user}.sock'), '-o', 'BatchMode=yes',
                   '-o', 'ProxyCommand=false', '-o', 'ConnectTimeout=20', f'{user}@{host}',
                   shlex.join([py, '-B', '-c', script, 'pack', record['remote_output'], packed(authority).decode()])]
    report = transfer(command, a.destination, authority, a.seconds)
    print(json.dumps(dict(status='PASS', destination=str(a.destination), parts=len(selected), files=len(report['files']),
                          payload_bytes=report['payload_bytes'], compressed_bytes=report['compressed_bytes'],
                          seconds=report['seconds'], receipt_sha256=sha(a.destination/'transport-receipt.json'))))


if __name__ == '__main__':
    main()
