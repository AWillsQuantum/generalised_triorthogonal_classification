"""Build the distance-two worker with isolated shared logical-prefix enumeration."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native', type=Path, default=ROOT/'code/code/native')
    p.add_argument('--native-build', type=Path, required=True)
    p.add_argument('--cxx', default='g++')
    p.add_argument('--gmp-include', type=Path)
    p.add_argument('--gmp-library', default='-lgmp')
    p.add_argument('--output', type=Path, default=HERE/'prefix-worker-v2')
    args = p.parse_args()
    objects = sorted(p for p in args.native_build.glob('*.o')
                     if p.stem != 'utsp_native' and not p.stem.startswith('bliss_'))
    if not objects or not (args.native_build/'libbliss.a').is_file():
        raise RuntimeError('Build the original native dependencies first using baseline/build.py')
    flags = ['-O3', '-std=c++20', '-pthread', '-DUTSP_HAVE_BLISS', '-DBLISS_USE_GMP',
             '-I'+str(args.native/'include'), '-I'+str(args.native_build/'include')]
    if args.gmp_include:
        flags.append('-I'+str(args.gmp_include))
    command = [args.cxx, *flags, str(HERE/'worker_prefix_v2.cpp'),
               str(HERE/'prefix_native/marked_code_canonical.cpp'), *map(str, objects),
               str(args.native_build/'libbliss.a'), args.gmp_library, '-o', str(args.output)]
    subprocess.run(command, check=True)
    sources = [HERE/'worker_prefix_v2.cpp', HERE/'tensor_graph_prefix.hpp', HERE/'tensor_line_graph_prefix.hpp', Path(__file__),
               *sorted((HERE/'exact_native').glob('*.[ch]pp')),
               *sorted((HERE/'prefix_native').glob('*.[ch]pp')),
               *args.native.glob('src/*.cpp'), *args.native.glob('include/utsp/*.hpp')]
    record = dict(command=command,
                  sources={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                  binary_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                  arithmetic='GMP exact group orders, orbit sizes and census sums')
    args.output.with_suffix('.build.json').write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    main()
