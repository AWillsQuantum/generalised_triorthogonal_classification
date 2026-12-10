"""Build separate q13-capable exact raw-prefix and per-candidate tensor workers."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,default=ROOT/'code/code/native')
    p.add_argument('--native-build',type=Path,required=True)
    p.add_argument('--cxx',default='g++')
    p.add_argument('--gmp-include',type=Path)
    p.add_argument('--gmp-library',default='-lgmp')
    p.add_argument('--output-dir',type=Path,default=HERE)
    args=p.parse_args()
    objects=sorted(p for p in args.native_build.glob('*.o')
                   if p.stem!='utsp_native' and not p.stem.startswith('bliss_'))
    if not objects or not (args.native_build/'libbliss.a').is_file():
        raise RuntimeError('Original native dependency build is missing')
    flags=['-O3','-std=c++20','-pthread','-DUTSP_HAVE_BLISS','-DBLISS_USE_GMP',
           '-I'+str(args.native/'include'),'-I'+str(args.native_build/'include')]
    if args.gmp_include:
        flags.append('-I'+str(args.gmp_include))
    args.output_dir.mkdir(parents=True,exist_ok=True)
    for name,unit,additional in [
        ('raw-prefix-worker-q13','raw_prefix_worker_q13.cpp',[HERE/'prefix_native/marked_code_canonical.cpp']),
        ('tensor-worker-q13','tensor_worker_q13.cpp',[])]:
        output=args.output_dir/name
        command=[args.cxx,*flags,str(HERE/'staged_native'/unit),*map(str,additional),*map(str,objects),
                 str(args.native_build/'libbliss.a'),args.gmp_library,'-o',str(output)]
        subprocess.run(command,check=True)
        sources=[HERE/'staged_native'/unit,HERE/'tensor_graph_prefix.hpp',HERE/'tensor_line_graph_prefix.hpp',
                 Path(__file__),*sorted((HERE/'prefix_native').glob('*.[ch]pp')),
                 *sorted((HERE/'exact_native').glob('*.[ch]pp')),
                 *args.native.glob('src/*.cpp'),*args.native.glob('include/utsp/*.hpp')]
        record=dict(command=command,sources={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                    binary_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                    arithmetic='GMP exact census; unchanged canonical schemes through intrinsic dimension thirteen')
        output.with_suffix('.build.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    main()
