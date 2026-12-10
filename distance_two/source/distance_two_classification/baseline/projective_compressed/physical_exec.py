"""Execute within distinct allocated Linux physical cores; never widen affinity."""
import json,os
from pathlib import Path
import sys

workers=int(sys.argv[1]);command=sys.argv[2:]
if workers<1 or not command:raise ValueError('Supply positive workers and command')
allowed=sorted(os.sched_getaffinity(0));seen=set();selected=[]
for cpu in allowed:
    topology=Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
    key=((topology/'physical_package_id').read_text().strip(),(topology/'core_id').read_text().strip())
    if key in seen:continue
    seen.add(key);selected.append(cpu)
    if len(selected)==workers:break
if len(selected)!=workers:raise RuntimeError(f'Only {len(selected)} distinct allocated physical cores for {workers} workers')
os.sched_setaffinity(0,selected)
print(json.dumps(dict(kind='physical_affinity',allocated_logical_cpus=allowed,selected_physical_cpus=selected)),flush=True)
os.execvp(command[0],command)
