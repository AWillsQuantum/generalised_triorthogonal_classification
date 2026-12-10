"""Build isolated weight-layer experiments using an existing frozen native manifest."""
from pathlib import Path
import json,subprocess,hashlib
HERE=Path(__file__).resolve().parent
base=HERE.parent
manifest=json.loads((base/'raw-prefix-worker-q13.build.json').read_text())
command=manifest['command']
source=str(base/'staged_native/raw_prefix_worker_q13.cpp')
old=str(base/'prefix_native/marked_code_canonical.cpp')
start=next(i for i,x in enumerate(command) if x.endswith('/staged_native/raw_prefix_worker_q13.cpp'))
flags=command[:start]
objects=command[start+2:-2]
for name,inputs in [('raw-worker-layers',[HERE/'raw_worker_layers.cpp',HERE/'marked_code_canonical.cpp']),('audit-layers',[HERE/'audit.cpp',base/'prefix_native/marked_code_canonical.cpp',HERE/'marked_code_canonical.cpp'])]:
 out=HERE/name
 cmd=[*flags,*map(str,inputs),*objects,'-o',str(out)]
 subprocess.run(cmd,check=True)
 out.with_suffix('.build.json').write_text(json.dumps({'command':cmd,'sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*inputs,HERE/'marked_code_canonical.hpp',Path(__file__)]},'binary_sha256':hashlib.sha256(out.read_bytes()).hexdigest()},indent=2)+'\n')
