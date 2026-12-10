"""Prepare and run direct pairing-graph solves for positive q11 checkpoints."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parents[1] / 'unit_native_output'))
import codec

ROWS = struct.Struct('>11I')
NATIVE = 'tensor-worker-length31'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def write(path, value):
    temp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    temp.write_text(json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n')
    temp.replace(path)


def check_rows(rows):
    codec.replay(30, 11, list(rows), dict(status=2, intrinsic=11))


def extract(args):
    physical_pin = sha(args.physical)
    candidates = {}
    report_pins = []
    with args.physical.open('rb') as source:
        for report_path, pin in args.report:
            report_path = Path(report_path)
            assert sha(report_path) == pin
            report_pins.append(pin)
            directory = report_path.parent
            report = load(report_path)
            identity = directory / 'identity.json'
            assert report['complete_assigned_ranges'] and sha(identity) == report['identity_sha256']
            assert load(identity)['input_sha256'] == physical_pin
            assert [r['range_id'] for r in report['receipts']] == report['range_ids']
            for entry in report['receipts']:
                path = directory / 'chunks' / f"{entry['range_id']:09}.json"
                assert sha(path) == entry['sha256']
                receipt = load(path)
                stats = receipt['independent_replay']
                assert (stats['status'], stats['n'], stats['k']) == ('PASS', 30, 11)
                assert receipt['inputs']['identity_sha256'] == sha(identity)
                assert receipt['inputs']['range_id'] == entry['range_id']
                if not stats['unsupported']:
                    continue
                payload = path.with_suffix('.bin').read_bytes()
                assert hashlib.sha256(payload).hexdigest() == receipt['data_sha256']
                header = codec.HEADER.unpack_from(payload)
                assert header == (b'D2UNO11\0',30,11,stats['first'],stats['count'],1,80,bytes(24))
                assert len(payload) == 64 + 80*stats['count']
                flags = payload[72::80]
                assert flags.count(2) == stats['unsupported']
                for offset, flag in enumerate(flags):
                    if flag != 2:
                        continue
                    index = stats['first'] + offset
                    ordinal, status, dimension = struct.unpack_from('>QBB', payload, 64+80*offset)
                    assert (ordinal, status, dimension) == (index, 2, 11)
                    source.seek(ROWS.size*index)
                    rows = ROWS.unpack(source.read(ROWS.size))
                    check_rows(rows)
                    words = tuple(codec.words(rows))
                    candidates.setdefault(words, dict(index=index, rows=rows, words=words))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = dict(schema='d2-q11-positive-graph-queries-v1', physical_sha256=physical_pin,
                  reports=report_pins, queries=[candidates[k] for k in sorted(candidates)])
    if args.output.exists():
        assert load(args.output) == json.loads(json.dumps(result))
    else:
        write(args.output, result)


def validate(query, graph):
    rows = query['rows']
    check_rows(rows)
    assert codec.words(rows) == query['words']
    assert graph['intrinsic_k'] == 11 and graph['canonicalization'] == 'pairing-product-graph-v1'
    basis = graph['witness']['basis_in_logical_rows']
    assert len(basis) == 11 and all(0 < b < 2048 for b in basis) and codec.rank(basis) == 11
    assert codec.words(codec.transform(rows, basis)) == graph['output_words']


def solve(args):
    root = args.stage
    manifest = root / 'manifest.json'
    assert sha(manifest) == args.manifest_sha256
    hashes = load(manifest)
    assert set(hashes) == {NATIVE, NATIVE+'.build.json', 'queries.json', 'graph_batch.py', 'codec.py'}
    assert all(sha(root/name) == pin for name,pin in hashes.items())
    assert sha(Path(__file__)) == hashes['graph_batch.py'] and sha(Path(codec.__file__)) == hashes['codec.py']
    assert load(root/(NATIVE+'.build.json'))['binary_sha256'] == hashes[NATIVE]
    queries = load(root/'queries.json')
    assert queries['schema'] == 'd2-q11-positive-graph-queries-v1'
    assert 1 <= args.workers <= 48
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    def evaluate(task):
        pos, query = task
        path = output / f'{pos:06}.json'
        if path.is_file():
            receipt = load(path)
            assert receipt['manifest_sha256'] == args.manifest_sha256 and receipt['query'] == query
            validate(query, receipt['graph'])
        else:
            graph = json.loads(subprocess.check_output(
                [str(root/NATIVE),'--witness','11',*map(str,query['rows'])], text=True, timeout=600))
            validate(query, graph)
            receipt = dict(manifest_sha256=args.manifest_sha256, query=query, graph=graph)
            write(path, receipt)
        return receipt
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(evaluate, enumerate(queries['queries'])))
    write(output/'graphs.json', dict(schema='d2-q11-positive-pairing-graphs-v1', status='PASS',
          manifest_sha256=args.manifest_sha256, queries_sha256=hashes['queries.json'], records=records))


if __name__ == '__main__':
    assert __debug__
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command', required=True)
    make = commands.add_parser('extract')
    make.add_argument('physical', type=Path)
    make.add_argument('output', type=Path)
    make.add_argument('--report', nargs=2, action='append', required=True)
    run = commands.add_parser('solve')
    run.add_argument('stage', type=Path)
    run.add_argument('manifest_sha256')
    run.add_argument('output', type=Path)
    run.add_argument('--workers', type=int, required=True)
    args = p.parse_args()
    if args.command == 'extract':
        extract(args)
    else:
        solve(args)
