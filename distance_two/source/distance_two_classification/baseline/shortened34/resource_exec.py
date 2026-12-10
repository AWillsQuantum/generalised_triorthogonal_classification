"""Set Linux process address-space ceiling before exec, without threaded preexec."""
import os,resource,sys
limit=int(sys.argv[1]);local=sys.argv[2]=='1';assert limit>=256 and sys.argv[2]in('0','1')
if sys.platform.startswith('linux'):resource.setrlimit(resource.RLIMIT_AS,(limit*1024*1024,limit*1024*1024))
elif not local:raise RuntimeError('Address-space limit requires Linux; explicit local-control override required')
os.execv(sys.argv[3],sys.argv[3:])
