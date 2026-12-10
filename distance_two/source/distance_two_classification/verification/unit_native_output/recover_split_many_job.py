"""Finite serial multi-interval orchestration of the reviewed splitter and frozen runner."""
import argparse, hashlib, json, os, pathlib, signal, subprocess, time
from resume_native_budget import command

H = pathlib.Path(__file__).resolve().parent
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', type=pathlib.Path, required=True)
    p.add_argument('--manifest-sha256', required=True)
    p.add_argument('--execution', type=pathlib.Path, required=True)
    p.add_argument('--execution-sha256', required=True)
    p.add_argument('--range-id', type=int, action='append', required=True)
    p.add_argument('--seconds', type=int, default=1700)
    a = p.parse_args()
    assert os.environ.get('SLURM_JOB_ID') and 300 <= a.seconds <= 3500
    assert sha(a.manifest) == a.manifest_sha256
    manifest = json.loads(a.manifest.read_bytes())
    for name, pin in manifest['sources'].items():
        assert sha(H / name) == pin
    assert sha(a.execution) == a.execution_sha256
    old = json.loads(a.execution.read_bytes())
    _, flags = command(old, 2, 300, 120)
    source = pathlib.Path(old['command'][2]).parent
    assert sha(source / 'manifest.json') == old['source_manifest_sha256']
    for name, pin in json.loads((source / 'manifest.json').read_bytes())['sources'].items():
        assert sha(source / name) == pin
    assert len(set(a.range_id)) == len(a.range_id) and 1 <= len(a.range_id) <= 16
    assert all(rid >= 0 and rid % 16 == int(flags['--shard']) for rid in a.range_id)
    campaign = pathlib.Path(flags['--output'])
    build_path = pathlib.Path(flags['--worker']).with_suffix('.build.json')
    assert sha(build_path) == flags['--worker-build-sha256']
    build = json.loads(build_path.read_bytes())
    assert sha(pathlib.Path(flags['--worker'])) == build['binary_sha256']
    audit_path = pathlib.Path(flags['--audit']).with_suffix('.build.json')
    assert sha(audit_path) == flags['--audit-build-sha256']
    assert sha(pathlib.Path(flags['--audit'])) == json.loads(audit_path.read_bytes())['binary_sha256']
    compiler = pathlib.Path(build['inputs']['command'][0])
    gmp = [pathlib.Path(x) for x in build['inputs']['command']
           if pathlib.Path(x).name.startswith('libgmp')]
    assert len(gmp) == 1 and sha(gmp[0]) == build['inputs']['gmp_sha256']
    os.environ['LD_LIBRARY_PATH'] = ':'.join((str(gmp[0].parent),
        str(compiler.parent.parent / 'lib64'), os.environ.get('LD_LIBRARY_PATH', '')))
    deadline = time.monotonic() + a.seconds
    stopped = False
    def interrupt(*_):
        nonlocal stopped
        stopped = True
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, interrupt)
    def run(args):
        remaining = deadline - time.monotonic()
        assert remaining > 1 and not stopped
        proc = subprocess.Popen([old['command'][0], '-B', *map(str, args)],
                                start_new_session=True)
        try:
            while True:
                if stopped:
                    raise InterruptedError('Allocated recovery interrupted')
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Allocated recovery deadline')
                try:
                    result = proc.wait(timeout=min(.25, remaining))
                    assert result == 0
                    break
                except subprocess.TimeoutExpired:
                    pass
        finally:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    pass
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            proc.wait()
    recoveries=[]
    for rid in a.range_id:
        recovery = campaign.parent / ('split-recovery-' + str(rid) + '-' + sha(H/'split_interval.py')[:16])
        recoveries.append(str(recovery))
        split_seconds = int(deadline-time.monotonic()) - 300
        assert split_seconds > 0
        run([H/'split_interval.py', '--source', source, '--plan', flags['--plan'],
             '--plan-sha256', flags['--plan-sha256'], '--input', flags['--input'],
             '--campaign', campaign, '--identity-sha256', sha(campaign/'identity.json'),
             '--worker', flags['--worker'], '--audit', flags['--audit'],
             '--recovery', recovery, '--range-id', rid, '--block', 256,
             '--workers', 8, '--seconds', split_seconds, '--native-seconds', min(900, split_seconds),
             '--memory-mib', 3072, '--total-memory-mib', 28672])
    remaining = min(300, int(deadline-time.monotonic())-5)
    assert remaining > 120
    run([H/'resume_native_budget.py', '--execution', a.execution,
         '--execution-sha256', a.execution_sha256, '--workers', 2,
         '--seconds', remaining, '--native-seconds', 120])
    print(json.dumps(dict(status='PASS',range_ids=a.range_id,
        original_execution_sha256=a.execution_sha256,
        source_manifest_sha256=a.manifest_sha256, recoveries=recoveries)), flush=True)

if __name__ == '__main__':
    main()
