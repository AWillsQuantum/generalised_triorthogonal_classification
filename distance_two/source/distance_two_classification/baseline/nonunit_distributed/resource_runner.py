"""Set a native address-space limit before exec, without unsafe threaded preexec hooks."""
import os
import resource
import sys

memory=int(sys.argv[1]);assert 64<=memory<=65536
limit=memory*1024*1024
if sys.platform.startswith('linux'):
    resource.setrlimit(resource.RLIMIT_AS,(limit,limit))
elif sys.platform=='darwin' and os.environ.get('D2_NONUNIT_LOCAL_CONTROL')=='1':
    pass  # Darwin does not implement the Linux address-space cap; explicit small controls only.
else:
    raise RuntimeError('Address-space limit requires Linux; explicit Darwin local-control override is available')
os.execv(sys.argv[2],sys.argv[2:])
