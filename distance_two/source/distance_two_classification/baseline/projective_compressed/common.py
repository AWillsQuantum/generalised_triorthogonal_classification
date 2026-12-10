"""Pinned helpers for indexed native projective descent (no merger semantics)."""
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_producer(path, expected):
    path = path.resolve()
    manifest = path/'production-source-manifest.json'
    if sha(manifest) != expected:
        raise ValueError('Wrong frozen producer manifest')
    root = path.parents[2]
    for name, digest in json.loads(manifest.read_bytes())['sources'].items():
        if sha(root/name) != digest:
            raise ValueError('Changed frozen producer source: '+name)
    spec = importlib.util.spec_from_file_location('frozen_projective_level', path/'level.py')
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    return old


def source_hashes():
    return {name: sha(HERE/name) for name in ('common.py', 'index.py', 'run.py', 'storage.py')}


def native_identity(old, worker, n, k, source):
    build_file = worker.with_suffix('.build.json')
    build = json.loads(build_file.read_bytes())
    if build['schema'] != 'd2-projective-descent-build-v1' or build['binary_sha256'] != sha(worker):
        raise ValueError('Wrong native build')
    for name, digest in build['inputs']['sources'].items():
        if sha(old.ROOT/name) != digest:
            raise ValueError('Changed native source: '+name)
    return dict(n=n, k=k, check_rows=[(1 << n)-1], mode='down', source=source,
                worker_sha256=sha(worker), build_sha256=sha(build_file), sources=old.source_hashes())
