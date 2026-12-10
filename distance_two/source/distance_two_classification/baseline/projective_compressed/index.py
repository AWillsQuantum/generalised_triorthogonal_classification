"""Stream a complete projective parent ledger into bounded byte-range metadata.

The index preserves every parent, including zero-output flags. It does not
replace the independent recursive ancestry audit or certify a child level.
"""
import argparse
import hashlib
import json
from math import factorial
from pathlib import Path
import subprocess
from common import load_producer, sha, source_hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--producer', type=Path, required=True)
    parser.add_argument('--producer-manifest-sha256', required=True)
    parser.add_argument('--validator', type=Path, required=True)
    parser.add_argument('--validator-source', type=Path, required=True)
    parser.add_argument('--chunk', type=int, default=512)
    parser.add_argument('--parent-audit', type=Path, required=True)
    parser.add_argument('--parent-audit-sha256', required=True)
    args = parser.parse_args()
    if not 1 <= args.chunk <= 512:
        raise ValueError('Chunk must be between 1 and 512 parents')
    old = load_producer(args.producer, args.producer_manifest_sha256)
    old.process_control.install_handlers()
    proof_path = args.parent.with_suffix('.proof.json')
    proof = json.loads(proof_path.read_bytes())
    n, parent_k = proof['n'], proof['k']
    if sha(args.parent_audit) != args.parent_audit_sha256:
        raise ValueError('Wrong independent parent ancestry certificate')
    audit = json.loads(args.parent_audit.read_bytes())
    matching = [x for x in audit['levels'] if (x['n'], x['k']) == (n, parent_k)]
    if audit['status'] != 'PASS' or len(matching) != 1 or matching[0]['proof_sha256'] != sha(proof_path):
        raise ValueError('Parent proof is not independently certified')
    if (proof['schema'] != 'd2-projective-descent-complete-v1' or n % 2
            or not 4 <= n <= 32 or not 2 <= parent_k < n//2
            or proof['check_rows'] != [(1 << n)-1]):
        raise ValueError('Unsupported complete projective parent')
    old.verify_parts(args.parent.parent, proof)
    validator_build = args.validator.with_suffix('.build.json')
    vb = json.loads(validator_build.read_bytes())
    if vb['schema'] != 'd2-projective-physical-build-v1' or vb['binary_sha256'] != sha(args.validator):
        raise ValueError('Wrong physical validator')
    disk = args.validator_source
    if vb['inputs']['sources'] != {name: sha(disk/name) for name in ('physical.cpp', 'build.py')}:
        raise ValueError('Physical validator source mismatch')
    digest = hashlib.sha256()
    entries = []
    previous = None
    count = mass = incidence = byte_offset = 0
    order = factorial(n)
    pending_payload = []
    pending_count = 0

    def validate_pending():
        nonlocal pending_count
        if not pending_count:
            return
        process = old.process_control.start([str(args.validator.resolve()), str(n), str(parent_k)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, separate_group=True)
        try:
            out, err = process.communicate(b''.join(pending_payload), timeout=120)
            if process.returncode or len(out.splitlines()) != pending_count:
                raise ValueError('Physical parent validation failed: '+err.decode(errors='replace'))
        finally:
            if process.poll() is None:
                old.stop(process)
            old.process_control.finished(process)
        pending_payload.clear()
        pending_count = 0
    with args.parent.open('rb') as stream:
        while True:
            lines = []
            for _ in range(args.chunk):
                line = stream.readline()
                if not line:
                    break
                lines.append(line)
            if not lines:
                break
            body = b''.join(lines)
            rows = [json.loads(line) for line in lines]
            for row in rows:
                key = tuple(row['key'])
                if previous is not None and key <= previous:
                    raise ValueError('Parent keys not strictly increasing')
                previous = key
                if (row['kind'] != 'projective_orbit' or len(row['logical_rows']) != parent_k
                        or row['automorphism_order'] <= 0 or row['orbit_size'] <= 0
                        or row['automorphism_order']*row['orbit_size'] != order):
                    raise ValueError('Incorrect parent flag or exact weight')
            payload = ''.join(' '.join(map(str, row['logical_rows']))+'\n' for row in rows).encode()
            pending_payload.append(payload)
            pending_count += len(rows)
            if pending_count >= 8192:
                validate_pending()
            local_mass = sum(row['orbit_size'] for row in rows)
            forms = [old.admissible(row['logical_rows'], n) for row in rows]
            local_incidence = sum(row['orbit_size']*forms[i] for i, row in enumerate(rows))
            entries.append(dict(start=count, count=len(rows), offset=byte_offset, bytes=len(body),
                sha256=hashlib.sha256(body).hexdigest(), payload_sha256=hashlib.sha256(payload).hexdigest(),
                mass=local_mass, admissible_functionals=sum(forms), weighted_incidence=local_incidence))
            count += len(rows)
            byte_offset += len(body)
            mass += local_mass
            incidence += local_incidence
            digest.update(body)
            if len(entries) % 1000 == 0:
                print(json.dumps(dict(kind='index_progress', parents=count)), flush=True)
    validate_pending()
    if (digest.hexdigest() != proof['ledger_sha256'] or count != proof['projective_orbits']
            or mass != proof['projective_mass'] or mass != proof['expected_projective_mass']):
        raise ValueError('Parent digest/count/mass mismatch')
    child_k = parent_k-1
    divisor = (1 << (n-2-2*child_k))-1
    if incidence % divisor:
        raise ValueError('Nonintegral child projective incidence')
    source = dict(ledger_sha256=digest.hexdigest(), proof_sha256=sha(proof_path),
                  parent_file=args.parent.name, source_k=parent_k, source_projective_only=True)
    result = dict(schema='d2-projective-parent-range-index-v1', n=n, k=child_k, source=source,
        parent_count=count, parent_mass=mass, child_weighted_incidence=incidence,
        child_extension_count=divisor, expected_child_projective_mass=incidence//divisor,
        chunk=args.chunk, ledger_bytes=byte_offset, ranges=entries,
        producer_manifest_sha256=args.producer_manifest_sha256, sources=source_hashes(),
        validator_sha256=sha(args.validator), validator_build_sha256=sha(validator_build),
        parent_ancestry_audit_sha256=args.parent_audit_sha256,
        ancestry_scope='complete parent independently certified; no child completeness claim')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    old.publish(args.output, old.packed(result))
    print(json.dumps(dict(index=str(args.output), sha256=sha(args.output), parents=count,
                          ranges=len(entries), expected_child_projective_mass=incidence//divisor)))


if __name__ == '__main__':
    main()
