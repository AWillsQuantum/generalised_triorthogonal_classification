"""Independent streamed projective ancestry, union and physical witness audit.

Canonical marked-flag keys and automorphism orders rely explicitly on the
reviewed, source-bound native canonicalizer. This does not claim an independent
recanonicalization of every flag. All remaining coverage and accounting are
reconstructed without importing the enumeration or materialization producers.
"""
import argparse
from collections import deque
import hashlib
import json
from math import factorial
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def path_under(root, name):
    path = (root/name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Evidence path escapes campaign')
    return path


def admissible(rows, n):
    # Independent column-first implementation, without producer helpers.
    labels = [0]*n
    for bit, row in enumerate(rows):
        for col in range(n):
            labels[col] |= ((row >> col) & 1) << bit
    if len(set(labels)) != n:
        raise ValueError('Nonprojective parent')
    differences = {labels[i] ^ labels[j] for i in range(n) for j in range(i)}
    return 2**len(rows)-1-len(differences)


def physical(binary, n, k, rows):
    payload = ''.join(' '.join(map(str, x['logical_rows']))+'\n' for x in rows)
    run = subprocess.run([str(binary), str(n), str(k)], input=payload, text=True,
                         capture_output=True, timeout=120, check=True)
    answer = [tuple(map(int, line.split())) for line in run.stdout.splitlines()]
    if len(answer) != len(rows) or any(len(row) != 2 for row in answer):
        raise ValueError('Independent physical audit truncated')
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--anchor-audit', type=Path, required=True)
    parser.add_argument('--expected-anchor-sha256', required=True)
    parser.add_argument('--anchor-k', type=int, required=True)
    parser.add_argument('--minimum-k', type=int, required=True)
    parser.add_argument('--expected-target-proof-sha256', required=True)
    parser.add_argument('--native-worker', type=Path, required=True)
    parser.add_argument('--expected-native-build-sha256', required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--physical', type=Path, required=True)
    parser.add_argument('--expected-physical-build-sha256', required=True)
    parser.add_argument('--scratch', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Audit output already exists; use a fresh immutable certificate path')
    if sha(args.anchor_audit) != args.expected_anchor_sha256:
        raise ValueError('Wrong independently trusted ancestry anchor')
    anchor = json.loads(args.anchor_audit.read_bytes())
    if anchor['status'] != 'PASS':
        raise ValueError('Anchor was not independently verified')
    selected = [level for level in anchor['levels'] if level['k'] == args.anchor_k]
    if len(selected) != 1 or not 1 <= args.minimum_k < args.anchor_k:
        raise ValueError('Wrong downward audit scope')
    if sha(args.directory/f'q{args.minimum_k:02}-ledger.proof.json') != args.expected_target_proof_sha256:
        raise ValueError('Completed target proof differs from the caller-pinned producer artifact')
    selected = selected[0]
    n = selected['n']
    build_path = args.native_worker.with_suffix('.build.json')
    if sha(build_path) != args.expected_native_build_sha256:
        raise ValueError('Wrong source-audited canonicalizer build')
    build = json.loads(build_path.read_bytes())
    if build['schema'] != 'd2-projective-descent-build-v1' or sha(args.native_worker) != build['binary_sha256']:
        raise ValueError('Canonicalizer binary changed')
    for name, digest in build['inputs']['sources'].items():
        if sha(args.source_root/name) != digest:
            raise ValueError('Reviewed canonicalizer source changed: '+name)
    physical_build = args.physical.with_suffix('.build.json')
    if sha(physical_build) != args.expected_physical_build_sha256:
        raise ValueError('Wrong independent physical build')
    pb = json.loads(physical_build.read_bytes())
    if (pb['binary_sha256'] != sha(args.physical) or pb['source_sha256'] != sha(HERE/'physical.cpp')):
        raise ValueError('Independent physical verifier changed')
    parent_path = args.directory/f'q{args.anchor_k:02}-ledger.jsonl'
    if sha(parent_path) != selected['ledger_sha256']:
        raise ValueError('Complete parent differs from independently audited flags')
    parent_count, parent_mass = selected['projective_orbits'], selected['projective_mass']
    args.scratch.mkdir(parents=True, exist_ok=True)
    results = []
    for k in range(args.anchor_k-1, args.minimum_k-1, -1):
        started = time.monotonic()
        proof_path = args.directory/f'q{k:02}-ledger.proof.json'
        ledger_path = args.directory/f'q{k:02}-ledger.jsonl'
        raw_path = args.directory/f'q{k:02}-raw.jsonl'
        proof = json.loads(proof_path.read_bytes())
        if (proof['schema'], proof['n'], proof['k'], proof['check_rows']) != (
                'd2-projective-descent-complete-v1', n, k, [(1 << n)-1]):
            raise ValueError('Wrong child scope')
        domain = proof['domain']
        if (domain['n'], domain['k'], domain['mode'], domain['check_rows'],
                domain['worker_sha256'], domain['build_sha256']) != (
                n, k, 'down', [(1 << n)-1], sha(args.native_worker), sha(build_path)):
            raise ValueError('Child canonicalizer contract changed')
        required_sources = {
            'distance_two_classification/baseline/projective_descent/'+name
            for name in ('build.py', 'level.py', 'worker.cpp')
        } | {'distance_two_classification/baseline/selfdual_descent/unit_level.py',
             'distance_two_classification/baseline/staged_production/process_control.py'}
        if set(domain['sources']) != required_sources:
            raise ValueError('Incomplete producer source closure')
        for name, digest in domain['sources'].items():
            if sha(args.source_root/name) != digest:
                raise ValueError('Child source changed: '+name)
        source = domain['source']
        if source != dict(parent_file=parent_path.name, source_k=k+1, source_projective_only=True,
                          ledger_sha256=sha(parent_path), proof_sha256=sha(parent_path.with_suffix('.proof.json'))):
            raise ValueError('Wrong complete parent source')
        # New, private derived database on each run: a prior producer or audit
        # database is never accepted as immutable evidence.
        with tempfile.TemporaryDirectory(prefix=f'd2-audit-q{k:02}-', dir=args.scratch) as temp:
            db = sqlite3.connect(Path(temp)/'union.sqlite')
            db.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA cache_size=-65536;'
                'CREATE TABLE union_flags(key BLOB PRIMARY KEY, body BLOB NOT NULL, aut TEXT NOT NULL, weight TEXT NOT NULL);'
                'CREATE TRIGGER conflicting_weight BEFORE INSERT ON union_flags WHEN EXISTS('
                'SELECT 1 FROM union_flags WHERE key=NEW.key AND (aut<>NEW.aut OR weight<>NEW.weight)) '
                'BEGIN SELECT RAISE(ABORT,"Conflicting native automorphism order"); END;')
            global_parent = total_incidence = total_mass = total_occurrences = 0
            last_parent_key = None
            parent_digest = hashlib.sha256()
            evidence_digest = hashlib.sha256()
            with parent_path.open('rb') as parent_stream:
                for number, part in enumerate(proof['parts']):
                    output = path_under(args.directory, part['output'])
                    receipt_path = path_under(args.directory, part['receipt'])
                    if sha(receipt_path) != part['receipt_sha256']:
                        raise ValueError('Native range receipt changed')
                    receipt = json.loads(receipt_path.read_bytes())
                    inputs = receipt['inputs']
                    if (inputs['domain'] != domain or inputs['start'] != global_parent
                            or not isinstance(inputs['count'], int) or inputs['count'] <= 0):
                        raise ValueError('Parent range has gap, overlap or altered native domain')
                    payload = []
                    part_mass = part_incidence = forms = 0
                    for _ in range(inputs['count']):
                        line = parent_stream.readline()
                        if not line:
                            raise ValueError('Parent range exceeds complete ledger')
                        row = json.loads(line)
                        key = tuple(row['key'])
                        if last_parent_key is not None and key <= last_parent_key:
                            raise ValueError('Parent ledger is not strictly ordered')
                        last_parent_key = key
                        if (row['kind'] != 'projective_orbit' or len(row['logical_rows']) != k+1
                                or row['automorphism_order'] <= 0 or row['orbit_size'] <= 0
                                or row['automorphism_order']*row['orbit_size'] != factorial(n)):
                            raise ValueError('Incorrect parent dimensions or mass')
                        allowed = admissible(row['logical_rows'], n)
                        part_mass += row['orbit_size']
                        forms += allowed
                        part_incidence += allowed*row['orbit_size']
                        payload.append(' '.join(map(str, row['logical_rows']))+'\n')
                        parent_digest.update(line)
                    if hashlib.sha256(''.join(payload).encode()).hexdigest() != inputs['payload_sha256']:
                        raise ValueError('Native input does not match assigned parent range')
                    out_digest = hashlib.sha256()
                    previous = None
                    footer = None
                    occurrences = 0
                    with output.open('rb') as stream:
                        for line in stream:
                            out_digest.update(line)
                            row = json.loads(line)
                            if footer is not None:
                                raise ValueError('Native output continues after final footer')
                            if row['kind'] == 'projective_complete':
                                footer = row
                                continue
                            if (set(row) != {'kind', 'key', 'logical_rows', 'automorphism_order', 'orbit_size'}
                                    or row['kind'] != 'projective_orbit' or len(row['logical_rows']) != k
                                    or len(row['key']) != k+3 or row['key'][0] != n+(1 << 8)+(k << 16)
                                    or row['automorphism_order'] <= 0 or row['orbit_size'] <= 0
                                    or row['automorphism_order']*row['orbit_size'] != factorial(n)):
                                raise ValueError('Incorrect child flag dimensions or mass')
                            key = struct.pack('>'+str(len(row['key']))+'Q', *row['key'])
                            if previous is not None and key <= previous:
                                raise ValueError('Native range keys not strictly ordered')
                            previous = key
                            # Ascending parent ranges, then ordered native
                            # records, select the exact earliest representative.
                            db.execute('INSERT OR IGNORE INTO union_flags VALUES(?,?,?,?)',
                                       (key, line, str(row['automorphism_order']), str(row['orbit_size'])))
                            occurrences += 1
                    if (out_digest.hexdigest() != part['output_sha256'] or receipt['output_sha256'] != part['output_sha256']
                            or footer is None or footer['input_orbits'] != inputs['count']
                            or footer['input_projective_orbits'] != inputs['count']
                            or footer['input_projective_mass'] != part_mass or footer['support_order'] != factorial(n)
                            or footer['admissible_functionals'] != forms or footer['weighted_incidence'] != part_incidence
                            or footer['distinct_projective_orbits'] != occurrences
                            or not occurrences <= footer['visited_child_orbits'] <= forms):
                        raise ValueError('Native evidence/footer fails independent range incidence')
                    evidence_digest.update(compact(part))
                    global_parent += inputs['count']
                    total_mass += part_mass
                    total_incidence += part_incidence
                    total_occurrences += occurrences
                    db.commit()
                    if number % 100 == 0:
                        print(json.dumps(dict(kind='independent_union', k=k, parts=number+1, total_parts=len(proof['parts']))), flush=True)
                if parent_stream.read(1):
                    raise ValueError('Native ranges omitted complete parents')
            if (global_parent != parent_count or proof['input_orbits'] != parent_count
                    or total_mass != parent_mass or parent_digest.hexdigest() != source['ledger_sha256']):
                raise ValueError('Full parent coverage or mass differs')
            divisor = 2**(n-2-2*k)-1
            if divisor <= 0 or total_incidence % divisor:
                raise ValueError('Invalid projective incidence division')
            expected_mass = total_incidence//divisor
            count = mass = nonzero = nonzero_mass = 0
            ledger_digest = hashlib.sha256()
            raw_digest = hashlib.sha256()
            cursor = db.execute('SELECT body FROM union_flags ORDER BY key')
            with ledger_path.open('rb') as ledger, raw_path.open('rb') as raw:
                while True:
                    batch = [json.loads(x[0]) for x in cursor.fetchmany(8192)]
                    if not batch:
                        break
                    checks = physical(args.physical.resolve(), n, k, batch)
                    for row, (rank, _) in zip(batch, checks, strict=True):
                        line = ledger.readline()
                        if not line or compact(json.loads(line)) != compact(row):
                            raise ValueError('Final ledger differs from independently reconstructed earliest union')
                        ledger_digest.update(line)
                        count += 1
                        mass += row['orbit_size']
                        if rank:
                            line = raw.readline()
                            candidate = dict(kind='raw_candidate', n=n, k=k, r=1, intrinsic_k=rank, d_Z=2,
                                error_coefficient=n*(n-1)//2, orbit_size=row['orbit_size'],
                                logical_rows=row['logical_rows'], check_rows=[(1 << n)-1])
                            if not line or json.loads(line) != candidate:
                                raise ValueError('Raw physical/radical witness differs from independent verifier')
                            raw_digest.update(line)
                            nonzero += 1
                            nonzero_mass += row['orbit_size']
                census = dict(kind='projective_census', coverage='all_projective_unit_isotropic_orbits', n=n, k=k, r=1,
                    quotient_dimension=n-2, projective_representatives=count, weighted_projective=mass,
                    nonzero_representatives=nonzero, weighted_nonzero=nonzero_mass)
                line = raw.readline()
                if not line or json.loads(line) != census or raw.read(1) or ledger.read(1):
                    raise ValueError('Incorrect/trailing raw census or ledger')
                raw_digest.update(line)
            db.close()
            if (ledger_digest.hexdigest() != proof['ledger_sha256'] or raw_digest.hexdigest() != proof['raw_sha256']
                    or proof['projective_orbits'] != count or mass != expected_mass or proof['projective_mass'] != mass
                    or proof['expected_projective_mass'] != mass or proof['weighted_parent_incidence'] != total_incidence
                    or proof['child_upper_extension_count'] != divisor or proof['census'] != census):
                raise ValueError('Final proof fails independently reconstructed mass/census')
        results.append(dict(n=n, k=k, projective_orbits=count, projective_mass=mass, nonzero_orbits=nonzero,
            raw_sha256=raw_digest.hexdigest(), ledger_sha256=ledger_digest.hexdigest(), proof_sha256=sha(proof_path),
            native_parts=len(proof['parts']), native_occurrences=total_occurrences,
            ordered_part_inventory_sha256=evidence_digest.hexdigest(), seconds=time.monotonic()-started))
        print(json.dumps(dict(kind='independent_level_pass', **results[-1])), flush=True)
        parent_count, parent_mass, parent_path = count, mass, ledger_path
    report = dict(schema='d2-projective-streamed-ancestry-verification-v1', status='PASS',
        scope='Complete projective orbit coverage; source-audited native flag keys/orders plus independent union/accounting/physical replay',
        independent_recanonicalization_of_all_flags=False, anchor_audit_sha256=sha(args.anchor_audit),
        anchor_ledger_sha256=selected['ledger_sha256'], anchor_k=args.anchor_k,
        target_proof_sha256=args.expected_target_proof_sha256,
        native_worker_sha256=sha(args.native_worker), native_build_sha256=sha(build_path),
        physical_worker_sha256=sha(args.physical), physical_build_sha256=sha(physical_build),
        sources={p.name: sha(p) for p in (HERE/'audit.py', HERE/'physical.cpp')}, levels=results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.building')
    temporary.write_bytes(compact(report)+b'\n')
    temporary.replace(args.output)


if __name__ == '__main__':
    main()
