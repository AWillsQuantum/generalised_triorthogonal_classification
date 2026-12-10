"""Retry safe cluster operations when the existing SSH master has no free session channel."""
import subprocess
import time


def transport(argv, *, capture=False):
    for delay in (1,2,4,8,16,32,60):
        result=subprocess.run(argv,stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE,text=True)
        if result.returncode==0:
            return result.stdout
        if 'Session open refused by peer' not in result.stderr and 'session open refused by peer' not in result.stderr:
            raise RuntimeError(result.stderr)
        time.sleep(delay)
    raise RuntimeError('No multiplexed session slot available after retries')
