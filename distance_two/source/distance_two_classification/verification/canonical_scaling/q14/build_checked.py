"""Build isolated checked Bliss, optionally with a q14 benchmark; never run q14."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def patch(source):
    source=source.replace('#include <climits>','#include <climits>\n#include <atomic>')
    anchor='namespace bliss {\n'
    assert source.count(anchor)==1
    source=source.replace(anchor,anchor+'''
#ifndef D2_BLISS_CERTIFICATE_LIMIT
#define D2_BLISS_CERTIFICATE_LIMIT (static_cast<std::size_t>(UINT_MAX)-3)
#endif
static std::atomic<unsigned long long> d2_certificate_peak{0};
static void d2_checked_certificate_size(const std::size_t size) {
  if(size > static_cast<std::size_t>(D2_BLISS_CERTIFICATE_LIMIT))
    throw std::overflow_error("D2 checked Bliss certificate limit exceeded");
  auto previous=d2_certificate_peak.load(std::memory_order_relaxed);
  while(size>previous && !d2_certificate_peak.compare_exchange_weak(
      previous,size,std::memory_order_relaxed)) {}
}
extern "C" unsigned long long d2_bliss_max_certificate_words() {
  return d2_certificate_peak.load(std::memory_order_relaxed);
}
''')
    anchor='const unsigned int v3)\n{\n  if(refine_compare_certificate)'
    assert source.count(anchor)==1
    source=source.replace(anchor,'''const unsigned int v3)
{
  // Check before any size_t -> unsigned narrowing and before three appends.
  d2_checked_certificate_size(certificate_current_path.size()+3);
  if(refine_compare_certificate)''')
    anchor='/* Copy the postfix of the previous best path */'
    assert source.count(anchor)==1
    source=source.replace(anchor,'''// Check before recomputing unsigned certificate indices or concatenating.
                              d2_checked_certificate_size(certificate_current_path.size()
                                + certificate_best_path.size() - postfix_start_cert);
                              /* Copy the postfix of the previous best path */''')
    return source


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bliss-source',type=Path,required=True)
    p.add_argument('--native-build',type=Path)
    p.add_argument('--native',type=Path,default=REPO/'code/code/native')
    p.add_argument('--cxx',default='g++')
    p.add_argument('--ar',default='ar')
    p.add_argument('--gmp-include',type=Path)
    p.add_argument('--gmp-library',default='-lgmp')
    p.add_argument('--certificate-limit',type=int)
    p.add_argument('--library-only',action='store_true',help='Build only guarded Bliss; no native objects or fixtures required')
    p.add_argument('--output',type=Path,default=HERE/'checked-build')
    args=p.parse_args()
    if not args.library_only and args.native_build is None:
        p.error('--native-build is required unless --library-only is used')
    if not (args.bliss_source/'abstractgraph.cc').is_file():
        p.error('--bliss-source must contain pinned upstream Bliss .cc sources, including abstractgraph.cc')
    args.output.mkdir(parents=True,exist_ok=True)
    target=args.output/'include/bliss'
    target.mkdir(parents=True,exist_ok=True)
    copied=[]
    for original in sorted(args.bliss_source.iterdir()):
        if original.suffix not in ('.hh','.h','.cc'):continue
        destination=target/original.name
        content=original.read_text()
        if original.name=='abstractgraph.cc':content=patch(content)
        destination.write_text(content)
        copied.append(dict(source=str(original),source_sha256=sha(original),copy_sha256=sha(destination)))
    # Keep the third-party license alongside the separate source copy.
    for name in ('COPYING','COPYING.LESSER','LICENSE'):
        original=args.bliss_source.parent/name
        if original.exists():shutil.copy2(original,args.output/name)
    flags=['-O3','-std=c++20','-pthread','-DNDEBUG','-DBLISS_USE_GMP','-DUTSP_HAVE_BLISS',
           '-I'+str(args.output/'include')]
    if not args.library_only:flags.append('-I'+str(args.native/'include'))
    if args.gmp_include:flags.append('-I'+str(args.gmp_include))
    if args.certificate_limit is not None:
        assert 3 <= args.certificate_limit <= 2**32-4
        flags.append('-DD2_BLISS_CERTIFICATE_LIMIT='+str(args.certificate_limit))
    objects=[];commands=[]
    for source in sorted(target.glob('*.cc')):
        if source.name=='bliss.cc':continue
        output=args.output/(source.stem+'.o')
        command=[args.cxx,*flags,'-c',str(source),'-o',str(output)]
        subprocess.run(command,check=True);commands.append(command);objects.append(output)
    library=args.output/'libbliss-checked.a'
    command=[args.ar,'rcs',str(library),*map(str,objects)]
    subprocess.run(command,check=True);commands.append(command)
    result=dict(schema='d2-checked-bliss-library-build-v1' if args.library_only else 'd2-checked-bliss-benchmark-build-v1',
                library=str(library),library_sha256=sha(library),library_only=args.library_only,
                certificate_limit=args.certificate_limit if args.certificate_limit is not None else 2**32-4,
                checked_source_copies=copied,commands=commands,
                sources={str(Path(__file__)):sha(Path(__file__))},
                q14_executed=False)
    if not args.library_only:
        native_objects=sorted(path for path in args.native_build.glob('*.o')
                              if path.stem!='utsp_native' and not path.stem.startswith('bliss_'))
        assert native_objects
        binary=args.output/'benchmark-q14-checked'
        command=[args.cxx,*flags,str(HERE/'benchmark.cpp'),*map(str,native_objects),str(library),
                 args.gmp_library,'-o',str(binary)]
        subprocess.run(command,check=True);commands.append(command)
        result.update(binary=str(binary),binary_sha256=sha(binary),
                      native_objects={str(path):sha(path) for path in native_objects})
        result['sources'].update({str(path):sha(path) for path in [HERE/'benchmark.cpp',HERE/'fixture30.hpp',HERE.parent/'tensor_line_graph.hpp']})
    (args.output/'build.json').write_text(json.dumps(result,indent=2)+'\n')
    print(library if args.library_only else binary)


if __name__=='__main__':main()
