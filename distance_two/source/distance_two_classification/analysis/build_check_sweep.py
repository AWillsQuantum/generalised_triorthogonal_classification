"""Build the rank-shard worker against an existing upstream native build."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--native-build',type=Path,required=True)
p.add_argument('--gmp-include',type=Path,required=True)
p.add_argument('--gmp-library',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--cxx',default='c++')
a=p.parse_args()
here=Path(__file__).resolve().parent
source=here/'check_domain_fast.cpp'
text=source.read_text()
assert text.count('int main(int argc,char** argv)')==1
build=a.output.parent
build.mkdir(parents=True,exist_ok=True)
header=build/'check_domain_core.hpp'
header.write_text(text.split('int main(int argc,char** argv)')[0])
command=[a.cxx,'-O3','-DNDEBUG','-DBLISS_USE_GMP','-std=c++20','-I'+str(a.native_build/'include'),'-I'+str(a.gmp_include),'-I'+str(build),str(here/'check_domain_step.cpp'),str(a.native_build/'libbliss.a'),str(a.gmp_library),'-o',str(a.output)]
subprocess.run(command,check=True)
paths=[source,here/'check_domain_step.cpp',Path(__file__),header,a.native_build/'libbliss.a',a.gmp_library,a.output]
record={'schema':'d2-check-domain-step-build-v1','command':command,'sha256':{str(f.resolve()):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}}
a.output.with_suffix('.build.json').write_text(json.dumps(record,indent=2)+'\n')
print(a.output)
