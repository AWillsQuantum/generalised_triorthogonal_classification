"""Resume an exactly pinned execution with a different finite runtime budget.

Only workers and runtime/memory budgets change. The frozen runner retains its
original plan, native binaries, identity, interval locks, and independent replay.
"""
import argparse, hashlib, json, os, pathlib

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def command(record, workers, seconds, native_seconds):
    assert record['schema'] == 'd2-unit11-full-cluster-normalization-execution-v3'
    assert 1 <= workers <= 8 and 0 < native_seconds < seconds <= 3500
    cmd = list(record['command'])
    assert cmd[1] == '-B' and pathlib.Path(cmd[2]).name == 'run.py'
    assert len(cmd[3:]) % 2 == 0
    flags = dict(zip(cmd[3::2], cmd[4::2]))
    assert len(flags) == len(cmd[3:]) // 2
    assert set(flags) == {'--plan', '--plan-sha256', '--input', '--output',
                         '--worker', '--worker-build-sha256', '--audit',
                         '--audit-build-sha256', '--workers', '--shards',
                         '--shard', '--memory-mib', '--total-memory-mib',
                         '--native-seconds', '--seconds'}
    assert flags['--shards'] == '16' and 0 <= int(flags['--shard']) < 16
    assert flags['--plan-sha256'] == record['plan_sha256']
    assert flags['--memory-mib'] == '3072'
    replacements = {'--workers': workers, '--seconds': seconds,
                    '--native-seconds': native_seconds,
                    '--total-memory-mib': workers * 3072 + 4096}
    for name, value in replacements.items():
        cmd[cmd.index(name) + 1] = str(value)
    return cmd, flags

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--execution', type=pathlib.Path, required=True)
    p.add_argument('--execution-sha256', required=True)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--seconds', type=int, default=2500)
    p.add_argument('--native-seconds', type=int, default=2100)
    a = p.parse_args()
    assert os.environ.get('SLURM_JOB_ID')
    assert sha(a.execution) == a.execution_sha256
    old = json.loads(a.execution.read_bytes())
    cmd, flags = command(old, a.workers, a.seconds, a.native_seconds)
    source = pathlib.Path(cmd[2]).parent
    manifest = source / 'manifest.json'
    assert sha(manifest) == old['source_manifest_sha256']
    for name, pin in json.loads(manifest.read_bytes())['sources'].items():
        assert sha(source / name) == pin
    assert sha(pathlib.Path(flags['--plan'])) == old['plan_sha256']
    build = pathlib.Path(flags['--worker']).with_suffix('.build.json')
    assert sha(build) == flags['--worker-build-sha256']
    b = json.loads(build.read_bytes())
    assert sha(pathlib.Path(flags['--worker'])) == b['binary_sha256']
    build_command = b['inputs']['command']
    gmp = [pathlib.Path(x) for x in build_command if pathlib.Path(x).name.startswith('libgmp')]
    assert len(gmp) == 1 and sha(gmp[0]) == b['inputs']['gmp_sha256']
    compiler = pathlib.Path(build_command[0])
    os.environ['LD_LIBRARY_PATH'] = ':'.join((str(gmp[0].parent),
        str(compiler.parent.parent / 'lib64'), os.environ.get('LD_LIBRARY_PATH', '')))
    evidence = dict(schema='d2-unit11-runtime-budget-resume-v1',
        job_id=os.environ['SLURM_JOB_ID'], original_execution_sha256=a.execution_sha256,
        controller_sha256=sha(pathlib.Path(__file__)), source_manifest_sha256=sha(manifest),
        command=cmd, scientific_identity_unchanged=True, complete=False)
    out = a.execution.parent / ('runtime-resume-' + os.environ['SLURM_JOB_ID'] + '.json')
    with out.open('x') as f:
        json.dump(evidence, f, indent=2)
        f.write('\n')
    os.execv(cmd[0], cmd)

if __name__ == '__main__':
    main()
