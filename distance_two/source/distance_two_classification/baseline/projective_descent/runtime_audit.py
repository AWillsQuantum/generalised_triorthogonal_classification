"""Fault tests for projective-descent native process groups and chunk resumes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dead(pid):
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='], capture_output=True, text=True)
    return result.returncode != 0 or result.stdout.strip().startswith('Z')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--worker', required=True, type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    wrapper = directory/'fault-worker'
    wrapper.write_text('#!'+sys.executable+'\n'+
        'import os,signal,subprocess,sys,time\n'+
        'if os.environ.get("D2_FAULT"):\n'+
        ' signal.signal(signal.SIGTERM,signal.SIG_IGN)\n'+
        ' child=subprocess.Popen([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(120)"])\n'+
        ' open(os.environ["D2_PIDFILE"],"w").write(str(os.getpid())+" "+str(child.pid))\n'+
        ' time.sleep(120)\n'+
        'os.execv('+repr(str(args.worker.resolve()))+',['+repr(str(args.worker.resolve()))+']+sys.argv[1:])\n')
    wrapper.chmod(0o700)
    build = json.loads(args.worker.with_suffix('.build.json').read_bytes())
    build['binary_sha256'] = sha(wrapper)
    build['test_only_fault_wrapper'] = True
    wrapper.with_suffix('.build.json').write_text(json.dumps(build)+'\n')
    seed = ROOT/'distance_two_classification/verification/selfdual-grouped-n16/level/q07-ledger.jsonl'
    command = [sys.executable, '-B', str(HERE/'level.py'), '16', '7', '', '--seed', str(seed),
               '--worker', str(wrapper), '--chunk', '8', '--workers', '1', '--job-seconds', '60']
    results = []
    for mode in ('native_timeout', 'job_timeout', 'parent_sigterm'):
        output = directory/mode
        pidfile = directory/(mode+'.pids')
        invocation = command.copy()
        invocation[5] = str(output)
        invocation += ['--seconds', '1' if mode == 'native_timeout' else '60']
        if mode == 'job_timeout':
            invocation[invocation.index('--job-seconds')+1] = '1'
        env = dict(os.environ, D2_FAULT='yes', D2_PIDFILE=str(pidfile))
        with (directory/(mode+'.log')).open('wb') as log:
            process = subprocess.Popen(invocation, stdout=log, stderr=subprocess.STDOUT, env=env)
            deadline = time.monotonic()+15
            while not pidfile.exists() and process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            if not pidfile.exists():
                raise AssertionError('Fault worker did not start')
            if mode == 'parent_sigterm':
                process.send_signal(signal.SIGTERM)
            code = process.wait(timeout=15)
        pids = list(map(int, pidfile.read_text().split()))
        deadline = time.monotonic()+3
        while not all(dead(pid) for pid in pids) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert code != 0 and all(dead(pid) for pid in pids), (mode, code, pids)
        assert not (output/'q07-ledger.proof.json').exists()
        assert not list(output.glob('q07-parts/*.receipt.json'))
        with (directory/(mode+'-resume.log')).open('wb') as log:
            subprocess.run(invocation, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=30)
        rows = (output/'q07-ledger.jsonl').read_bytes()
        results.append(dict(mode=mode, native_tree_dead=True, incomplete_receipts_absent=True,
                            resumed_ledger_sha256=hashlib.sha256(rows).hexdigest()))
    assert len({row['resumed_ledger_sha256'] for row in results}) == 1
    # A completed chunk is immutable: changing its bytes is not accepted as a
    # successful resume even when the final ledger already exists.
    output = directory/'native_timeout'
    part = next(output.glob('q07-parts/*.jsonl'))
    original = part.read_bytes()
    part.write_bytes(original+b' ')
    invocation = command.copy()
    invocation[5] = str(output)
    result = subprocess.run(invocation, capture_output=True, timeout=30)
    assert result.returncode != 0
    part.write_bytes(original)
    report = dict(passed=True, cases=results, tampered_chunk_rejected=True,
                  sources={str(path.relative_to(ROOT)): sha(path) for path in
                           (Path(__file__).resolve(), HERE/'level.py', HERE/'worker.cpp',
                            HERE.parent/'staged_production/process_control.py')},
                  worker_sha256=sha(args.worker), seed_sha256=sha(seed))
    (directory/'audit.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
