"""Build the length-through-33, all-nonunit-ranks projective census."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    'build.py': 'b6cafd9b8667e81fc8b4cdf6a3f3b563e8fa3e9d51bb15a6ef13e7eecb964db6',
    'parent-hashes.json': '8cb01a930b97abeed5d513524c1aaeb81214981ccd933e06dbaeb63d6d6e6f20',
    'feasible.hpp': 'b9cdb123d324e2551fc42cf2b7bf7800e3e2ec8c63d9392afb19fa280fb8cc81',
}


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Expected one copy of {old!r} in the parent source')
    return source.replace(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('legacy_worker', 'parent_snapshot', 'parent_worker', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    assert __debug__
    snapshot = args.parent_snapshot.resolve()
    assert all(digest(snapshot / name) == h for name, h in PINS.items())
    parent = args.parent_worker.resolve()
    subprocess.run([sys.executable, '-B', str(snapshot / 'build.py'), str(args.legacy_worker), str(parent)], check=True)
    parent_receipt = parent.with_suffix('.build.json')
    record = json.loads(parent_receipt.read_bytes())
    original = record['inputs']
    assert original['builder_sha256'] == PINS['build.py'] and record['binary_sha256'] == digest(parent)
    assert all(digest(parent.parent / name) == h for name, h in original['sources'].items())
    exe = args.output.resolve()
    assert parent.parent != exe.parent
    exe.parent.mkdir(parents=True, exist_ok=True)
    fragment = (HERE / 'high_rank.inc').read_text()
    sources = {}
    for name in original['sources']:
        src = (parent.parent / name).read_text()
        if name == 'raw.cpp':
            src = replace_once(src, 'n > 31', 'n > 33')
            src = replace_once(src, 'checks.size()<2 || checks.size()>4', 'checks.size()<2')
            src = replace_once(src, 'Supported check ranks are two through four', 'At least two check rows are required')
        if name == 'feasible.hpp':
            src = replace_once(src, '    Mask span[16]={0};', fragment + '\n    Mask span[16]={0};')
        path = exe.parent / name
        if path.exists():
            assert path.read_text() == src
        else:
            path.write_text(src)
        sources[name] = digest(path)
    cmd = [str(exe.parent / Path(arg).name) if Path(arg).parent == parent.parent else arg
           for arg in original['command'][:-1]] + [str(exe)]
    assert cmd[-2] == '-o' and all(str(exe.parent / name) in cmd for name in ('raw.cpp', 'marked.cpp'))
    compiler = subprocess.check_output([cmd[0], '--version'], text=True).splitlines()[0]
    assert compiler == json.loads(args.legacy_worker.with_suffix('.build.json').read_bytes())['inputs']['compiler']
    inputs = dict(parent_receipt_sha256=digest(parent_receipt), parent_binary_sha256=digest(parent),
                  builder_sha256=digest(Path(__file__)), span_fragment_sha256=digest(HERE / 'high_rank.inc'),
                  sources=sources, compiler=compiler, command=cmd)
    receipt = exe.with_suffix('.build.json')
    if receipt.exists():
        previous = json.loads(receipt.read_bytes())
        assert previous['inputs'] == inputs and previous['binary_sha256'] == digest(exe)
        return
    tmp = exe.with_name(exe.name + f'.build-{os.getpid()}')
    subprocess.run([*cmd[:-1], str(tmp)], check=True)
    tmp.replace(exe)
    receipt.write_text(json.dumps(dict(inputs=inputs, binary_sha256=digest(exe)), indent=2) + '\n')
    print(exe, digest(exe), flush=True)


if __name__ == '__main__':
    main()
