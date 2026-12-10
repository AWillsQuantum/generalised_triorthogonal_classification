"""Check scientific receipt equality and independent candidate interruption/recovery."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_stage import digest, cache_paths
from candidate import cached, compute, inputs_for, load_level
from pipeline import MemoryBudget, assemble, candidate_path, memory_reservation, subprocess_candidate


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-worker', type=Path, required=True)
    p.add_argument('--tensor-worker', type=Path, required=True)
    p.add_argument('--results16', type=Path, required=True)
    p.add_argument('--results22', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    baseline = HERE.parent
    root = baseline.parent
    compared = []
    for original in sorted((baseline/'staged-reference-receipts').glob('task-*-orbits.json')):
        actual = a.results16/original.name
        left, right = json.loads(original.read_text()), json.loads(actual.read_text())
        assert left['census'] == right['census'] and left['candidates'] == right['candidates']
        compared.append(dict(reference=str(original), reference_sha256=digest(original),
                             assembled=str(actual), assembled_sha256=digest(actual)))
    assert len(compared) == 86
    for index in (28, 29, 75):
        name = f'task-{index:06d}-orbits.json'
        original = root/'results/engaging/exact21-22-exact-d97c220a2d0261c0'/name
        actual = a.results22/name
        left, right = json.loads(original.read_text()), json.loads(actual.read_text())
        assert left['census'] == right['census'] and left['candidates'] == right['candidates']
        compared.append(dict(reference=str(original), reference_sha256=digest(original),
                             assembled=str(actual), assembled_sha256=digest(actual)))

    domain_path = baseline/'staged-regression-domain.json'
    domain = json.loads(domain_path.read_text())
    task = domain['tasks'][40]
    source_directory = a.results16/'raw-cache'/task['check_space_id']
    source_level, source_receipt = cache_paths(source_directory, task['k'])
    receipt, raw, census = load_level(source_level)
    assert len(raw) == 2
    reference = json.loads((baseline/'staged-reference-receipts/task-000040-orbits.json').read_text())
    (HERE/'validation').mkdir(exist_ok=True)
    faults = []
    with tempfile.TemporaryDirectory(prefix='candidate-recovery-', dir=HERE/'validation') as temporary:
        output = Path(temporary)
        directory = output/'raw-cache'/task['check_space_id']
        directory.mkdir(parents=True)
        level, level_receipt = cache_paths(directory, task['k'])
        shutil.copy2(source_level, level); shutil.copy2(source_receipt, level_receipt)
        control = output/'synthetic-timeout-control.txt'
        control.write_text('timeout')
        tensor = output/'synthetic-tensor-worker'
        replies = {' '.join(map(str, row['logical_rows'])):
                   {k: ref[k] for k in ('intrinsic_k', 'canonicalization', 'output_words')}
                   for row, ref in zip(raw, reference['candidates'])}
        target = ' '.join(map(str, raw[1]['logical_rows']))
        tensor.write_text('#!'+sys.executable+'\nimport json,pathlib,sys,time\n'+
                          'replies='+repr(replies)+'\n'+
                          'key=" ".join(sys.argv[2:])\n'+
                          'if key=='+repr(target)+' and pathlib.Path('+repr(str(control))+').read_text()=="timeout":time.sleep(60)\n'+
                          'print(json.dumps(replies[key]))\n')
        tensor.chmod(0o700)
        memory = MemoryBudget(2)
        destinations = [candidate_path(output, task, i, 'canonical') for i in range(2)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(subprocess_candidate, 'canonical', level, i, destinations[i], tensor, 1, memory, 1) for i in range(2)]
            states = [f.result()['state'] for f in futures]
        assert states == ['complete', 'timeout']
        assert destinations[0].exists() and not destinations[1].exists()
        peer_hash = digest(destinations[0])
        for i in range(2):
            compute(raw[i], receipt, 'width', candidate_path(output, task, i, 'width'))
        width_hashes = [digest(candidate_path(output, task, i, 'width')) for i in range(2)]
        assert not assemble(task, digest(domain_path), a.raw_worker, tensor, output)
        assert not (output/'task-000040-orbits.json').exists()
        faults.append('A timed-out tensor preserves its completed peer and independently completed widths; no incomplete final receipt is published')
        control.write_text('resume')
        result = subprocess_candidate('canonical', level, 1, destinations[1], tensor, 10, memory, 1)
        assert result['state'] == 'complete'
        assert digest(destinations[0]) == peer_hash
        assert [digest(candidate_path(output, task, i, 'width')) for i in range(2)] == width_hashes
        assert assemble(task, digest(domain_path), a.raw_worker, tensor, output)
        assembled = json.loads((output/'task-000040-orbits.json').read_text())
        assert assembled['census'] == reference['census'] and assembled['candidates'] == reference['candidates']
        assert assemble(task, digest(domain_path), a.raw_worker, tensor, output)
        faults.append('Retrying only the interrupted tensor reconstructs the exact original candidate order, output IDs, widths and schedules')
        original = destinations[0].read_bytes()
        altered = json.loads(original)
        altered['result']['output_words'][0] ^= 1
        destinations[0].write_text(json.dumps(altered))
        try:
            cached(destinations[0], inputs_for(raw[0], receipt, 'canonical', tensor))
        except ValueError:
            pass
        else:
            raise AssertionError('Altered canonical cache was accepted')
        destinations[0].write_bytes(original)
        faults.append('Per-candidate result tampering is rejected')

    assert [memory_reservation(q) for q in (9, 10, 11, 12, 13)] == [1, 2, 6, 12, 24]
    budget = MemoryBudget(24)
    used = peak = 0
    lock = threading.Lock()
    def reserve(amount):
        nonlocal used, peak
        assert budget.acquire(amount)
        with lock:
            used += amount; peak = max(peak, used)
            assert used <= 24
        time.sleep(.01)
        with lock:
            used -= amount
        budget.release(amount)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(reserve, [24, 12, 12, 6, 6, 2]))
    assert used == 0 and budget.available == 24 and not MemoryBudget(12).acquire(24)
    faults.append('Concurrent tensor reservations remain within budget; an oversized task is deferred')
    result = dict(schema='d2-staged-adapter-regression-v1', passed=True,
                  original_receipts_compared=len(compared), through16=86, selected22=[28,29,75],
                  comparisons=compared, fault_checks=faults, maximum_observed_reserved_gib=peak,
                  raw_worker_sha256=digest(a.raw_worker), tensor_worker_sha256=digest(a.tensor_worker),
                  source_sha256={name: digest(HERE/name) for name in ('raw_stage.py','candidate.py','pipeline.py','process_control.py','test_stages.py')})
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='comparisons'}, indent=2))


if __name__ == '__main__':
    main()
