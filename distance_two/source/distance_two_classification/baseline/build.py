"""Build the repeated-syndrome baseline using the published native sources and Bliss."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native', type=Path, default=ROOT / 'code/code/native')
    p.add_argument('--native-build', type=Path, default=HERE / 'native-build')
    p.add_argument('--cxx', default='g++')
    p.add_argument('--gmp-include', type=Path)
    p.add_argument('--gmp-library', default='-lgmp')
    p.add_argument('--use-existing-native-build', action='store_true')
    p.add_argument('--output', type=Path, default=HERE / 'worker')
    args = p.parse_args()
    if not args.use_existing_native_build:
        command=[sys.executable,str(args.native / 'build.py'),'--build-dir',str(args.native_build),
                 '--cxx',args.cxx,'--gmp-library',args.gmp_library]
        if args.gmp_include:
            command.extend(['--gmp-include',str(args.gmp_include)])
        subprocess.run(command,check=True)
    objects=sorted(p for p in args.native_build.glob('*.o')
                   if p.stem!='utsp_native' and not p.stem.startswith('bliss_'))
    if not objects or not (args.native_build / 'libbliss.a').is_file():
        raise RuntimeError('Native objects or Bliss archive missing')
    command=[args.cxx,'-O3','-std=c++20','-pthread','-I'+str(args.native/'include'),'-I'+str(args.native_build/'include'),'-DBLISS_USE_GMP',
             str(HERE/'worker.cpp'),*map(str,objects),str(args.native_build/'libbliss.a'),
             args.gmp_library,'-o',str(args.output)]
    if args.gmp_include:
        command.append('-I'+str(args.gmp_include))
    subprocess.run(command,check=True)
    sources=[HERE/'worker.cpp',HERE/'tensor_graph.hpp',Path(__file__),*args.native.glob('src/*.cpp'),*args.native.glob('include/utsp/*.hpp')]
    record=dict(command=command,sources={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sources)},
                binary_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    args.output.with_suffix('.build.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    main()
