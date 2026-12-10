"""Track subprocesses so termination cannot leave candidate process groups running."""
import os
import atexit
import signal
import subprocess
import threading
import time

LOCK = threading.RLock()
STOP = threading.Event()
ACTIVE = {}


def start(command, *, separate_group=False, **kwargs):
    with LOCK:
        if STOP.is_set():
            raise RuntimeError('Pipeline is stopping; refusing another subprocess')
        process = subprocess.Popen(command, start_new_session=separate_group, **kwargs)
        ACTIVE[process.pid] = (process, separate_group)
        return process


def finished(process):
    with LOCK:
        ACTIVE.pop(process.pid, None)


def install_handlers():
    exit_signal = [signal.SIGTERM]
    def stop(signum, frame):
        exit_signal[0] = signum
        STOP.set()
    def cleanup():
        STOP.wait()
        # A separate prestarted thread waits out any in-flight spawn. Signal
        # handlers never reenter a spawn lock, and children inherit no blocked
        # signal mask. No new process can start after STOP was set.
        with LOCK:
            active = list(ACTIVE.values())
        for signum in (signal.SIGTERM, signal.SIGKILL):
            for process, group in active:
                try:
                    if group:
                        os.killpg(process.pid, signum)
                    elif process.poll() is None:
                        process.send_signal(signum)
                except ProcessLookupError:
                    pass
            if signum == signal.SIGTERM:
                time.sleep(0.2)
        os._exit(128+exit_signal[0])
    cleanup_thread = threading.Thread(target=cleanup, daemon=True)
    cleanup_thread.start()
    # Main may finish after SIGTERM closed its direct child but before the
    # cleanup thread's SIGKILL reaches a resistant descendant. Keep teardown
    # alive until the registered cleanup has completed (it calls os._exit).
    atexit.register(lambda: cleanup_thread.join() if STOP.is_set() else None)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
