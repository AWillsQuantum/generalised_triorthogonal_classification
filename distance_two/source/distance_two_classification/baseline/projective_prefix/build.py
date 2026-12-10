"""Build the isolated unit-check feasibility prototype, using reviewed dependencies."""
import json,subprocess,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
old=HERE.parent/'marked_layers/production-build-reviewed/raw-worker-layers.build.json'
record=json.loads(old.read_text());cmd=record['inputs']['command']
start=next(i for i,x in enumerate(cmd) if x.endswith('/raw_worker_layers.cpp'))
output=HERE/'raw-worker-projective'
command=[*cmd[:start],str(HERE/'raw_worker_projective.cpp'),str(HERE/'marked_code_canonical.cpp'),*cmd[start+2:-2],'-o',str(output)]
subprocess.run(command,check=True)
output.with_suffix('.build.json').write_text(json.dumps({'command':command,'parent_build_sha256':hashlib.sha256(old.read_bytes()).hexdigest(),'binary_sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [HERE/'raw_worker_projective.cpp',HERE/'marked_code_canonical.cpp',HERE/'marked_code_canonical.hpp',Path(__file__)]}},indent=2)+'\n')
