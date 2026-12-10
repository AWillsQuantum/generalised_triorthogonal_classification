"""Exercise complete-level caching, interrupted replay, integrity and real width receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_prefix import cache_paths, digest, identity, native_prefix, read_cache, width_task
sys.path.insert(0, str(HERE.parent))
from merge import read_tasks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    task_root = HERE.parent.parent
    domain_path = task_root/'data/check-spaces-through29.json'
    check = next(c for c in json.loads(domain_path.read_text())['check_spaces'] if c['n'] == 8)
    tasks = [dict(index=q-1, check_space_id=check['id'], n=8, r=1, k=q,
                  check_rows=check['check_rows'], supported=True) for q in (1, 2, 3)]
    cases = []
    (HERE/'validation').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cache-test-', dir=HERE/'validation') as directory:
        root = Path(directory)
        # The real native worker supplies all scientific records in this test.
        native = subprocess.check_output([str(args.worker.resolve()), '8', '3', *map(str, check['check_rows'])], text=True)
        records = [json.loads(line) for line in native.splitlines()]
        assert [r['k'] for r in records if r['kind'] == 'census'] == [1, 2, 3]
        control = root/'synthetic-interruption-mode.txt'
        control.write_text('timeout')
        fake = root/'synthetic-replay-worker'
        fake.write_text('#!'+sys.executable+'\n'+
                       'import json,pathlib,sys,time\n'+
                       'records='+repr(native.splitlines())+'\n'+
                       'control=pathlib.Path('+repr(str(control))+')\n'+
                       'for line in records:\n'+
                       ' record=json.loads(line)\n'+
                       ' if record["k"]>int(sys.argv[2]):break\n'+
                       ' if record["k"]==3 and record["kind"]=="census" and control.read_text()=="timeout":time.sleep(60)\n'+
                       ' print(line,flush=True)\n')
        fake.chmod(0o700)
        cache_output = root/'synthetic-cache'
        first = native_prefix(fake, tasks[0], 2, 'test-domain', cache_output, 5)
        assert first['state'] == 'complete'
        cache = cache_output/'prefix-cache'/check['id']
        old = {q: [digest(f) for f in cache_paths(cache, q)] for q in (1, 2)}
        interrupted = native_prefix(fake, tasks[0], 3, 'test-domain', cache_output, 1)
        assert interrupted['state'] == 'timeout' and interrupted['completed_dimensions'] == [1, 2]
        assert not cache_paths(cache, 3)[1].exists()
        assert old == {q: [digest(f) for f in cache_paths(cache, q)] for q in (1, 2)}
        cases.append('Interrupted q3 cannot publish a completion receipt; q1/q2 survive byte-for-byte')
        control.write_text('complete')
        replay = native_prefix(fake, tasks[0], 3, 'test-domain', cache_output, 5)
        assert replay['state'] == 'complete' and cache_paths(cache, 3)[1].exists()
        assert old == {q: [digest(f) for f in cache_paths(cache, q)] for q in (1, 2)}
        cases.append('Larger maximum q reuses earlier cache identities and validates replay bytes')
        raw, _ = cache_paths(cache, 1)
        original = raw.read_bytes()
        raw.write_bytes(original+b' ')
        try:
            read_cache(cache, identity(tasks[0], 'test-domain', digest(fake)))
        except ValueError:
            pass
        else:
            raise AssertionError('Changed cache bytes were accepted')
        raw.write_bytes(original)
        cases.append('SHA256 mismatch is rejected')

        manifest = dict(schema='d2-logical-task-domain-v1', minimum_length=8, maximum_length=8,
                        sources={str(domain_path): digest(domain_path)}, check_spaces=[check],
                        tasks=tasks, supported_logical_dimension=12)
        manifest_path = root/'manifest.json'
        manifest_path.write_text(json.dumps(manifest)+'\n')
        output = root/'real-results'
        real = native_prefix(args.worker, tasks[0], 3, digest(manifest_path), output, 10)
        assert real['state'] == 'complete'
        assert width_task(tasks[2], digest(manifest_path), digest(args.worker), output)
        _, results, receipts = read_tasks(manifest_path, [output])
        assert set(results) == {2} and len(results[2]['candidates']) == 1
        candidate = results[2]['candidates'][0]
        assert (candidate['n'], candidate['N'], candidate['w'], candidate['d_Z']) == (8, 4, 4, 2)
        assert results[2]['census'] == records[-1]
        assert width_task(tasks[2], digest(manifest_path), digest(args.worker), output)
        cases.append('Real n8 native prefix plus exact width gives CCZ costs (8,4,4), accepted by existing merger and resumable')
    result = dict(schema='d2-prefix-cache-regression-v1', passed=True, checks=cases,
                  worker_sha256=digest(args.worker), adapter_sha256=digest(HERE/'run_prefix.py'),
                  batch_sha256=digest(HERE/'batch_prefix.py'), test_sha256=digest(__file__),
                  real_native_stdout_sha256=hashlib.sha256(native.encode()).hexdigest())
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
