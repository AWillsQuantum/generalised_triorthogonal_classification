"""Bindings shared by the isolated batched adapter; scientific functions stay frozen."""
import hashlib
import importlib
import json
from pathlib import Path
import sys


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()


def load_staged(path):
    path=Path(path).resolve();sys.path.insert(0,str(path))
    modules={name:importlib.import_module(name) for name in ['candidate','pipeline','raw_stage','process_control']}
    for name,module in modules.items():
        if Path(module.__file__).resolve()!=path/(name+'.py'):raise ValueError('Wrong frozen staged module: '+name)
    return modules


def bindings(staged):
    staged=Path(staged).resolve();root=staged.parents[2]
    paths=[staged/name for name in ['candidate.py','pipeline.py','raw_stage.py','process_control.py']]
    paths += [staged.parent/'run.py',root/'research/verification/width.py',root/'code/code/protocol_checks.py']
    return {str(p):digest(p) for p in paths}


def atomic(path,data):
    import os
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp-'+str(os.getpid()))
    temporary.write_text(json.dumps(data,indent=2)+'\n');temporary.replace(path)
