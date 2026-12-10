"""Finite read-only follow-up of the already running Apple replay."""
import fcntl
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[2]
auditor = here/'audit_v2.py'
pin = '93ea796b30f459fa69d13e54472da21051f31ad8244c320e9596fd6276b514a5'
lock = (here/'watch.lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
deadline = time.monotonic()+7200
last = None
while time.monotonic() < deadline:
    count = sum(1 for p in (root/'results/laptop/ten-parts-64d33eeace9d06ea').glob('part-*/complete.json'))
    if count != last:
        assert hashlib.sha256(auditor.read_bytes()).hexdigest() == pin
        command = [sys.executable,'-B',str(auditor)]
        if count == 26:
            command.append('--require-complete')
        result = subprocess.run(command,capture_output=True,text=True,timeout=120)
        print(result.stdout,end='',flush=True)
        if result.returncode:
            print(result.stderr,flush=True)
            raise SystemExit(result.returncode)
        last = count
        if count == 26:
            raise SystemExit(0)
    time.sleep(20)
print(json.dumps(dict(status='WAIT_EXPIRED',compared_parts=last)),flush=True)
raise SystemExit(3)
