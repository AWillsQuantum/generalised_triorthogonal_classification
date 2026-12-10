"""Portable dependency-free finite symplectic pair-orbit worker."""
import argparse,hashlib,json,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--cxx',default='c++');p.add_argument('--output',type=Path,default=H/'pairs');a=p.parse_args();assert not a.output.exists()
cmd=[a.cxx,'-O3','-std=c++20',str(H/'pairs.cpp'),'-o',str(a.output)];subprocess.run(cmd,check=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();a.output.with_suffix('.build.json').write_text(json.dumps(dict(command=cmd,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],source_sha256=sha(H/'pairs.cpp'),builder_sha256=sha(Path(__file__).resolve()),binary_sha256=sha(a.output)),indent=2)+'\n')
