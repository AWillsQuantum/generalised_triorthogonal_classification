"""Audit a strictly rank-truncated check sweep without claiming full length exhaustion."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import itertools
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'baseline/indexed_domain'))
from json_stream import object_events

def domain_metadata(path):
    result = {}
    for kind, key, value in object_events(path):
        if kind == 'value':
            result[key] = value
        elif kind == 'item' and key != 'check_spaces':
            result.setdefault(key, []).append(value)
        elif kind == 'end' and key != 'check_spaces':
            result.setdefault(key, [])
    return result

def domain_checks(path):
    for kind, key, value in object_events(path):
        if kind == 'item' and key == 'check_spaces':
            yield value


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rref(rows):
    rows = list(rows)
    index = 0
    for column in range(max(rows, default=0).bit_length()-1, -1, -1):
        pivot = next((j for j in range(index, len(rows)) if rows[j] >> column & 1), None)
        if pivot is None:
            continue
        rows[index], rows[pivot] = rows[pivot], rows[index]
        for j in range(len(rows)):
            if j != index and rows[j] >> column & 1:
                rows[j] ^= rows[index]
        index += 1
    return tuple(rows[:index])


def valid_code(rows, n, rank):
    assert len(rows) == rank and rref(rows) == rows
    assert all(0 < row < 1 << n for row in rows)
    words = [0]
    for a in rows:
        words += [word ^ a for word in words]
    assert min(word.bit_count() for word in words[1:]) >= 8
    for i, a in enumerate(rows):
        assert a.bit_count() % 2 == 0
        for j in range(i):
            assert (a & rows[j]).bit_count() % 2 == 0
            for k in range(j):
                assert (a & rows[j] & rows[k]).bit_count() % 2 == 0


def validate_batch(payload):
    codes, n, rank = payload
    for code in codes:
        valid_code(code, n, rank)
    return len(codes)


def validate_rank(children, n, rank, workers):
    if workers <= 1:
        for code in children:
            valid_code(code,n,rank)
        return
    iterator=iter(children);completed=0;finished=False
    with ProcessPoolExecutor(max_workers=workers) as pool:
        pending=set()
        while pending or not finished:
            while not finished and len(pending)<2*workers:
                batch=list(itertools.islice(iterator,512))
                if not batch:
                    finished=True
                else:
                    pending.add(pool.submit(validate_batch,(batch,n,rank)))
            if pending:
                done,pending=wait(pending,return_when=FIRST_COMPLETED)
                for future in done:completed+=future.result()
    assert completed==len(children)


def parents(path, n, rank, expected):
    lines = path.read_text().splitlines()
    assert lines[0].split() == ['D2CHECK1', str(n), '8', '1', str(rank), str(len(expected))]
    actual = [tuple(map(int, line.split())) for line in lines[1:]]
    assert actual == sorted(expected)


def audit(args):
    sweep = args.sweep
    domain_path = sweep/'partial-domain.json'
    domain = domain_metadata(domain_path)
    expected_checks = iter(domain_checks(domain_path))
    run = json.loads((sweep/'run.json').read_text())
    n = run['n']
    assert run['minimum_check_weight'] == 8 and run['triorthogonal'] is True
    ceiling = max(r for r in range(1, n//2+1)
                  if sum((8+(1 << i)-1)//(1 << i) for i in range(r)) <= n)
    assert run['rank_ceiling'] == domain['rank_ceiling'] == ceiling
    assert domain['minimum_length'] == domain['maximum_length'] == n
    assert domain['complete'] is False and domain['native_sha256'] == run['native_sha256']
    assert 1<=args.maximum_rank<ceiling
    assert digest(args.native) == run['native_sha256']
    build = json.loads(args.build_receipt.read_text())
    assert run['native_sha256'] in build['sha256'].values()
    snapshot = json.loads(args.snapshot_manifest.read_text())
    source_hashes = {}
    for name in ['check_domain_fast.cpp', 'check_domain_step.cpp', 'build_check_sweep.py']:
        keys = [key for key in build['sha256'] if Path(key).name == name]
        assert len(keys) == 1
        reference = snapshot['distance_two_classification/analysis/'+name]
        assert build['sha256'][keys[0]] == reference
        source_hashes[name] = reference
    previous = [()]
    shortened = []
    level_sizes = []
    selected_count = 0
    rank_counts = Counter()
    validated_count = 0
    censuses = []
    total_cpu = 0.0
    inventory = {}
    shard_count = 0
    for rank in range(1, args.maximum_rank+1):
        level = sweep/f'rank-{rank:02}'
        input_path = level/'parents.txt'
        parents(input_path, n, rank-1, previous)
        input_hash = digest(input_path)
        inventory[str(input_path.relative_to(sweep))] = input_hash
        children = set()
        position = tested = feasible = 0
        receipts = sorted(level.glob('*.receipt.json'))
        for receipt_path in receipts:
            receipt = json.loads(receipt_path.read_text())
            assert receipt['input_sha256'] == input_hash
            assert receipt['native_sha256'] == run['native_sha256']
            assert receipt['start'] == position
            assert receipt['count'] == min(run['chunk'], len(previous)-position) > 0
            output_path = receipt_path.with_name(receipt_path.name.replace('.receipt.json', '.jsonl'))
            assert digest(output_path) == receipt['output_sha256']
            entries = [json.loads(line) for line in output_path.read_text().splitlines()]
            assert entries and entries[-1] == receipt['summary']
            summary = entries[-1]
            assert summary['kind'] == 'range_complete'
            assert (summary['n'], summary['parent_rank'], summary['parent_total']) == (n, rank-1, len(previous))
            assert summary['start'] == position and summary['count'] == receipt['count']
            assert len(entries)-1 == summary['children']
            codes = [tuple(entry['check_rows']) for entry in entries[:-1] if entry['kind'] == 'child']
            assert len(codes) == len(entries)-1 and codes == sorted(set(codes))
            children.update(codes)
            position += receipt['count']
            tested += summary['tested']
            feasible += summary['feasible']
            total_cpu += summary['cpu_seconds']
            inventory[str(output_path.relative_to(sweep))] = receipt['output_sha256']
            inventory[str(receipt_path.relative_to(sweep))] = digest(receipt_path)
            shard_count += 1
        assert position == len(previous)
        expected_outputs = {f.name.replace('.receipt.json', '.jsonl') for f in receipts}
        assert {f.name for f in level.glob('*.jsonl')} == expected_outputs
        validate_rank(children,n,rank,args.validation_workers)
        full = eligible = 0
        for code in sorted(children):
            points = [sum((row >> j & 1) << i for i, row in enumerate(code)) for j in range(n)]
            if 0 in points:
                continue
            full += 1
            if len(set(points)) == n:
                continue
            eligible += 1
            key = hashlib.sha256(json.dumps(code, separators=(',', ':')).encode()).hexdigest()[:16]
            check = dict(id=f'n{n}-r{rank}-{key}', n=n, r=rank, check_rows=list(code))
            assert next(expected_checks) == check
            selected_count += 1
            rank_counts[rank] += 1
        census = dict(n=n, r=rank, parents=len(previous), tested=tested, feasible=feasible,
                      classes=len(children), full_support=full, distance_two_eligible=eligible,
                      parent_sha256=input_hash, ranges=len(receipts))
        assert json.loads((level/'census.json').read_text()) == census
        inventory[str((level/'census.json').relative_to(sweep))] = digest(level/'census.json')
        censuses.append(census)
        current_shortened = []
        for code in children:
            support = 0
            for row in code:
                support |= row
            if support == (1 << n)-1:
                continue
            zero = next(j for j in range(n) if not (support >> j & 1))
            mask = (1 << zero)-1
            current_shortened.append(tuple((row & mask) | ((row >> (zero+1)) << zero) for row in code))
        shortened.extend(current_shortened)
        level_sizes.append(len(current_shortened))
        validated_count += len(children)
        previous = sorted(children)
        print(f'Validated n={n}, rank={rank}, classes={len(children)}, eligible={eligible}', flush=True)
        if not previous:
            break
    assert previous and len(level_sizes) == args.maximum_rank
    assert {f.name for f in sweep.glob('rank-*') if f.is_dir()} == {f'rank-{r:02}' for r in range(1, len(level_sizes)+1)}
    assert domain['census'] == censuses
    assert next(expected_checks, None) is None
    assert abs(total_cpu-domain['cumulative_cpu_seconds']) < 1e-7
    status = json.loads((sweep/'status.json').read_text())
    assert status['complete'] is False and status['n'] == n
    assert status['completed_rank'] == len(level_sizes) and status['eligible_classes'] == selected_count
    for name in ['run.json', 'status.json', 'partial-domain.json']:
        inventory[name] = digest(sweep/name)

    # Deleting one zero coordinate maps every non-full-support length-n code
    # bijectively to all length-(n-1) classes, after exact canonicalization.
    stream = ''.join(f'{n-1} {len(code)} '+ ' '.join(map(str, code))+'\n' for code in shortened)
    completed = subprocess.run([str(args.canonical.resolve())], input=stream, text=True,
                               capture_output=True, check=True)
    canonical = [tuple(json.loads(line)) for line in completed.stdout.splitlines()]
    assert len(canonical) == len(shortened)
    prior = json.loads((args.previous_sweep/'domain.json').read_text())
    assert prior['complete'] is True and prior['maximum_length'] == n-1
    prefix_counts = []
    offset = 0
    for rank, count in enumerate(level_sizes, 1):
        actual = set(canonical[offset:offset+count])
        assert len(actual) == count
        offset += count
        directory = args.previous_sweep/f'rank-{rank:02}'
        expected = set()
        for f in directory.glob('*.jsonl'):
            for line in f.read_text().splitlines():
                entry = json.loads(line)
                if entry['kind'] == 'child':
                    expected.add(tuple(entry['check_rows']))
        assert actual == expected, (rank, len(actual), len(expected))
        prefix_counts.append(dict(rank=rank, matched_classes=count))
    return dict(schema='d2-partial-check-sweep-audit-v1', passed=True, length=n, complete=False,
                scope=f'All check ranks1..{args.maximum_rank} only; higher ranks unexamined. This is not a complete H or logical domain.',
                domain_sha256=digest(domain_path), native_sha256=digest(args.native),
                build_receipt_sha256=digest(args.build_receipt),
                snapshot_manifest_sha256=digest(args.snapshot_manifest), source_hashes=source_hashes,
                verifier_sha256=digest(__file__), streaming_parser_sha256=digest(Path(__file__).resolve().parents[1]/'baseline/indexed_domain/json_stream.py'), canonicalizer_sha256=digest(args.canonical),
                previous_sweep_domain_sha256=digest(args.previous_sweep/'domain.json'),
                zero_coordinate_prefix_matches=prefix_counts,
                completed_rank=len(level_sizes), rank_ceiling=ceiling,
                completed_shards=shard_count, validated_rank_classes=validated_count,
                full_support_classes=sum(c['full_support'] for c in censuses),
                eligible_classes=selected_count, retained_by_rank=dict(sorted(rank_counts.items())),
                native_cpu_seconds=total_cpu, receipt_sha256_inventory=inventory)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['sweep', 'native', 'build-receipt', 'snapshot-manifest', 'canonical', 'previous-sweep', 'output']:
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--validation-workers',type=int,default=4)
    p.add_argument('--maximum-rank',type=int,required=True)
    args = p.parse_args()
    assert not args.output.exists() and __debug__
    assert args.validation_workers >= 1
    record = audit(args)
    args.output.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps({k: v for k, v in record.items() if k != 'receipt_sha256_inventory'}, indent=2))


if __name__ == '__main__':
    main()
