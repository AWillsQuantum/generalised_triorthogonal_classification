"""Bound a fresh graph subprocess before exec; no scientific transformations."""
import os
import resource
import sys

if __name__ == '__main__':
    mib = int(sys.argv[1])
    assert mib >= 1 and len(sys.argv) >= 3
    cap = mib * 1024 * 1024
    old = resource.getrlimit(resource.RLIMIT_AS)[1]
    if old != resource.RLIM_INFINITY:
        cap = min(cap, old)
    # Darwin reserves a large dyld address range; use the parent's measured RSS
    # admission/monitor instead. Linux retains a strict virtual-address cap.
    if sys.platform != 'darwin':
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    os.execv(sys.argv[2], sys.argv[2:])
