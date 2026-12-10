#!/usr/bin/env python3
"""Fault-injection wrapper: delay in a grandchild, then run the real worker."""
import os
from pathlib import Path
import subprocess
import sys

delay=float(os.environ.get('D2_STAGED_FAULT_DELAY','5'))
ignore_term='import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN); ' if os.environ.get('D2_STAGED_FAULT_IGNORE_TERM')=='1' else ''
child=subprocess.Popen([sys.executable,'-c',ignore_term+f'import time; time.sleep({delay!r})'],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
Path(os.environ['D2_STAGED_FAULT_PIDFILE']).write_text(str(child.pid)+'\n')
child.wait()
target=Path(__file__).resolve().parents[2]/'baseline/tensor-worker-q13'
# macOS strips DYLD_* when entering the /usr/bin/env shebang interpreter.
if os.environ.get('D2_STAGED_TEST_DYLD'):
    os.environ['DYLD_LIBRARY_PATH']=os.environ['D2_STAGED_TEST_DYLD']
os.execv(str(target),[str(target),*sys.argv[1:]])
