"""Apply a Linux virtual-memory ceiling before starting the immutable graph worker."""
import os,resource,sys
if __name__=='__main__':
    assert sys.platform.startswith('linux') and len(sys.argv)>=3
    mib=int(sys.argv[1]);assert mib>=256
    cap=mib*1024*1024;hard=resource.getrlimit(resource.RLIMIT_AS)[1]
    if hard!=resource.RLIM_INFINITY:cap=min(cap,hard)
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap));os.execv(sys.argv[2],sys.argv[2:])
