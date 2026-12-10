"""Independent comparison of existing Apple and Engaging q10 restriction scans.

No enumeration worker or producer/collector module is imported or executed.
A small replay helper uses the pinned complete cubic catalogue invariant.
Distinct physical representatives are retained and checked separately.
"""
import argparse
import hashlib
import json
import struct
import subprocess
import os
from pathlib import Path

D = Path(__file__).resolve().parents[3]
E_STAGE = 'ten-parts-19ef9c79aa82e7b3'
M_STAGE = 'ten-parts-64d33eeace9d06ea'
E_PIN = '19ef9c79aa82e7b33a30d4d27dcb0eb6782b3f90b79966a1fc57c0e7de975930'
M_PIN = '64d33eeace9d06ea170e6c8d4683a7bdffd1fec61bc432589d46f97f0407b401'
PARTITION_PIN = '45f1e0efba58e43d571582eeb7a50bbe13945ad2c082b7472ed5c6b09e7f1d68'
PHYSICAL_PIN = '4d1e6dee412bf4f3156f0c57a5fb6edaf1bbef13aee2f975ffb873fee71f8809'

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def need(condition, message):
    if not condition:
        raise ValueError(message)

def rank(rows):
    pivots = {}
    for value in rows:
        while value:
            bit = value.bit_length()-1
            if bit in pivots:
                value ^= pivots[bit]
            else:
                pivots[bit] = value
                break
    return len(pivots)

def physical(rows):
    need(len(rows) == 10 and all(0 < v < 1 << 30 for v in rows), 'Invalid witness row encoding')
    need(rank([*rows, (1 << 30)-1]) == 11, 'Dependent physical witness')
    need(all(v.bit_count() % 2 == 0 for v in rows), 'Odd logical/check overlap')
    need(all((a & b).bit_count() % 2 == 0 for a in rows for b in rows), 'Nonisotropic physical witness')
    columns = {sum(((row >> coordinate) & 1) << i for i, row in enumerate(rows))
               for coordinate in range(30)}
    need(len(columns) == 30, 'Nonprojective physical witness')
    contractions = [sum((((row & rows[j] & rows[k]).bit_count() & 1) << place)
                        for place, (j, k) in enumerate((j, k) for j in range(10) for k in range(j+1, 10)))
                    for row in rows]
    need(rank(contractions) == 10, 'Witness does not have intrinsic dimension ten')
    # Inclusive cut formula; unit check has rank one at every nonempty suffix.
    # The full final prefix gives the order-independent matching lower bound.
    unit = (1 << 30)-1
    cut_widths = [rank([v & ((1 << j)-1) for v in [*rows, unit]]) for j in range(1, 31)]
    need(max(cut_widths) == cut_widths[-1] == 11, 'Wrong exact unit width')

def hits(path, targets):
    records = []
    seen = set()
    for line in path.read_bytes().splitlines():
        record = tuple(map(int, line.split()))
        need(len(record) == 12, 'Malformed target/witness record')
        index, key, *rows = record
        need((key, index) in targets and index not in seen, 'Unknown or repeated target index')
        seen.add(index)
        physical(rows)
        records.append(record)
    return sorted(records)

def authenticate_stage(stage, pin):
    path = D/'staging'/stage
    need(sha(path/'plan.json') == pin, 'Wrong campaign plan')
    plan = read(path/'plan.json')
    for name, expected in plan['files'].items():
        need(sha(path/name) == expected, 'Changed pinned source '+name)
    need(plan['partition_sha256'] == PARTITION_PIN, 'Wrong common physical partition')
    need(plan['block'] == 2048 and plan['lanes'] == [[i] for i in range(26)], 'Wrong block/part domain')
    return path, plan

def verify_part(site, stage, plan, part, number, targets):
    path = D/'results'/site/stage/f'part-{number:05d}'
    complete_path = path/'complete.json'
    complete_pin = sha(complete_path)
    complete = read(complete_path)
    search = read(path/'scan/search.json')
    manifest_path = path/'input/manifest.json'
    manifest = read(manifest_path)
    need(complete['part'] == number and complete['plan_sha256'] == sha(D/'staging'/stage/'plan.json'), 'Wrong part authority')
    need(complete['partition_sha256'] == PARTITION_PIN and complete['physical_sha256'] == part['physical_sha256'], 'Wrong physical part')
    need(complete['search_sha256'] == sha(path/'scan/search.json'), 'Changed complete search receipt')
    need(search['status'] == 'PASS' and search['n'] == 30 and search['parent_normal_orbits'] is True, 'Wrong scan semantics')
    need(search['first_parent'] == 0 and search['end_parent'] == part['parents'] == search['sample'] == complete['parents'], 'Wrong parent interval')
    need(search['catalog_basis'] is False and search['workers'] == plan['workers'], 'Wrong scan mode')
    need(manifest['files'] == dict(plan['files'], **{'parents-u32be.bin': part['physical_sha256']}), 'Wrong materialized input manifest')
    need(manifest['block'] == 2048 and manifest['plan_sha256'] == complete['plan_sha256'], 'Wrong checkpoint source')
    identity = search['identity']
    need(identity['package_sha256'] == sha(manifest_path) and identity['parent_file_sha256'] == part['physical_sha256'], 'Wrong native input identity')
    need(identity['target_sha256'] == plan['files']['targets.bin'], 'Wrong target catalogue')
    native = path/'scan/restrict-normal-orbits'
    need(sha(native) == identity['native_sha256'], 'Changed actual compiled worker')
    magic = native.read_bytes()[:4].hex()
    need(magic == ('7f454c46' if site == 'engaging' else 'cffaedfe'), 'Expected ELF/Mach-O compiled workers')
    need(search['source_sha256'] == plan['files']['restrict_normal_orbits.cpp'], 'Wrong native source')
    need(search['bounds_sha256'] == manifest['bounds_sha256'] == read(D/'staging'/stage/'targets.json')['bounds_sha256'], 'Wrong target bound authority')
    starts = list(range(0, part['parents'], 2048))
    need(set(search['parts']) == set(map(str, starts)), 'Missing or overlapping checkpoint domain')
    totals = [0]*6
    blocks = []
    first_witnesses = {}
    for first in starts:
        receipt = path/f'scan/hits-{first:08d}.json'
        text = receipt.with_suffix('.txt')
        record = read(receipt)
        need(sha(receipt) == search['parts'][str(first)], 'Changed block receipt')
        need(record['identity'] == identity and record['first'] == first, 'Wrong block native identity')
        count = min(2048, part['parents']-first)
        counts = record['counts']
        need(len(counts) == 6 and counts[:2] == [count, 2047*count], 'Wrong block hyperplane domain')
        need(counts[1:] == sorted(counts[1:], reverse=True) and counts[-1] >= 0, 'Invalid nested filter counts')
        need(record['sha256'] == sha(text), 'Changed checkpoint witness bytes')
        records = hits(text, targets)
        need(len(records) == counts[-1], 'Wrong block target count')
        for witness in records:
            first_witnesses.setdefault(witness[0], witness)
        blocks.append((first, counts, records))
        totals = [x+y for x, y in zip(totals, counts)]
    for field, value in zip(('sample','hyperplanes','projective_hyperplanes','selected_projective_hyperplanes','intrinsic10_hyperplanes'), totals):
        need(search[field] == value, 'Aggregate count differs: '+field)
    final = path/'scan/hits.txt'
    need(sha(final) == search['hits_sha256'], 'Changed aggregate witness bytes')
    final_records = hits(final, targets)
    need(final_records == sorted(first_witnesses.values()) and len(final_records) == search['resolved'] == complete['hits'], 'Wrong earliest aggregate witnesses')
    need(sha(complete_path) == complete_pin, 'Part changed while being audited')
    evidence = dict(complete_sha256=complete_pin, search_sha256=sha(path/'scan/search.json'),
                    input_manifest_sha256=sha(manifest_path), native_sha256=identity['native_sha256'],
                    native_magic=magic, hits_sha256=sha(final), counts=totals, targets=search['resolved'])
    return blocks, final_records, evidence

def replay_build(stage):
    here = Path(__file__).resolve().parent
    destination = here/'build-v2'
    destination.mkdir(exist_ok=True)
    native, receipt = destination/'replay', destination/'build.json'
    inputs = {str(p.relative_to(D)): sha(p) for p in (here/'replay.cpp', stage/'invariant.h')}
    need(inputs[str((stage/'invariant.h').relative_to(D))] == '7c24597ed1137f2af67a87bff7402412dc90fbd2adf2a75f96f8a780cd143dd8', 'Wrong complete cubic invariant')
    if receipt.exists():
        build = read(receipt)
        need(build['inputs'] == inputs and build['binary_sha256'] == sha(native), 'Changed replay build')
    else:
        temporary = destination/f'replay-{os.getpid()}.writing'
        command = ['c++','-std=c++20','-O3','-I'+str(stage),str(here/'replay.cpp'),'-o',str(temporary)]
        subprocess.run(command, check=True, timeout=120)
        temporary.replace(native)
        build = dict(schema='d2-q10-physical-invariant-replay-build-v1', inputs=inputs,
                     binary_sha256=sha(native), command=command,
                     compiler=subprocess.check_output(['c++','--version'], text=True))
        receipt.write_text(json.dumps(build, indent=2)+'\n')
    return native, dict(receipt_sha256=sha(receipt), **build)

def replay_records(records, native):
    rows = sorted({tuple(record[2:]) for record in records})
    if not rows:
        return
    result = subprocess.run([str(native)], input=''.join(' '.join(map(str,row))+'\n' for row in rows),
                            capture_output=True, text=True, check=True, timeout=120)
    keys = list(map(int,result.stdout.split()))
    need(len(keys) == len(rows), 'Wrong invariant replay output count')
    actual = dict(zip(rows,keys))
    for record in records:
        physical(record[2:])
        need(actual[tuple(record[2:])] == record[1], 'Physical cubic class differs from target')

def compare_records(left, right, context):
    need([(r[0],r[1]) for r in left] == [(r[0],r[1]) for r in right], context+': target indices/classes differ')
    return [dict(context=context, target_index=a[0], invariant=a[1], engaging=list(a[2:]),
                 apple=list(b[2:]), cost=dict(n=30,N=11,w=11))
            for a,b in zip(left,right) if a != b]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-complete', action='store_true')
    args = parser.parse_args()
    e_path, e_plan = authenticate_stage(E_STAGE, E_PIN)
    m_path, m_plan = authenticate_stage(M_STAGE, M_PIN)
    need(e_plan['files'] == m_plan['files'], 'Scientific source closure differs across compilers')
    need(m_plan['original_stage_sha256'] == E_PIN and m_plan['complete_physical_authority_sha256'] == PHYSICAL_PIN, 'Unbound Apple derivative')
    need(sha(D/'results/unit30-q11-complete/availability.json') == PHYSICAL_PIN, 'Changed complete physical source')
    source = D/'data/restriction30-after-preload-parts'
    need(sha(source/'partition.json') == PARTITION_PIN, 'Changed common physical partition')
    partition = read(source/'partition.json')
    need(len(partition['parts']) == 26, 'Wrong part domain')
    targets_raw = (e_path/'targets.bin').read_bytes()
    targets = set(struct.iter_unpack('<QI', targets_raw))
    need(len(targets)*12 == len(targets_raw), 'Duplicated target catalogue records')
    native, replay = replay_build(e_path)
    out = Path(__file__).resolve().parent/'results-v2'
    out.mkdir(exist_ok=True)
    compared = []
    pending = []
    for number, part in enumerate(partition['parts']):
        if not all((D/'results'/site/stage/f'part-{number:05d}/complete.json').exists()
                   for site, stage in (('engaging', E_STAGE), ('laptop', M_STAGE))):
            pending.append(number)
            continue
        need(sha(source/part['name']) == part['physical_sha256'] and (source/part['name']).stat().st_size == 44*part['parents'], 'Common physical bytes differ')
        e_blocks, e_hits, e_evidence = verify_part('engaging', E_STAGE, e_plan, part, number, targets)
        m_blocks, m_hits, m_evidence = verify_part('laptop', M_STAGE, m_plan, part, number, targets)
        replay_records([r for blocks in (e_blocks,m_blocks) for _,_,records in blocks for r in records], native)
        need(len(e_blocks) == len(m_blocks), 'Block domains differ')
        differences = []
        for (first, counts, records), (other_first, other_counts, other_records) in zip(e_blocks,m_blocks):
            need(first == other_first and counts == other_counts, f'PART {number}: block {first} domain/counts differ')
            differences += compare_records(records, other_records, f'block-{first}')
        differences += compare_records(e_hits,m_hits,'aggregate')
        need(e_evidence['native_sha256'] != m_evidence['native_sha256'], 'Expected independent native compiler builds')
        report = dict(schema='d2-q10-cross-compiler-part-v2', status='PASS', part=number,
                      parents=part['parents'], physical_sha256=part['physical_sha256'],
                      engaging=e_evidence, apple=m_evidence, sorted_target_indices=[v[0] for v in e_hits],
                      witnesses=len(e_hits), exact_block_counts_and_target_classes=True,
                      exact_representative_equality=not differences, representative_differences=differences,
                      aggregate_raw_bytes_equal=e_evidence['hits_sha256']==m_evidence['hits_sha256'],
                      physical_witness_replay=True, complete_cubic_invariant_replay=replay,
                      common_cost=dict(n=30,N=11,w=11), auditor_sha256=sha(Path(__file__)))
        destination = out/f'part-{number:05d}.json'
        body = (json.dumps(report, sort_keys=True, separators=(',', ':'))+'\n').encode()
        if destination.exists():
            need(destination.read_bytes() == body, 'Previously audited part changed')
        else:
            temporary = destination.with_suffix('.writing')
            temporary.write_bytes(body)
            temporary.rename(destination)
        compared.append(dict(part=number, parents=part['parents'], sha256=sha(destination)))
    if args.require_complete:
        need(not pending, 'Apple replay has not finished every original part')
    summary = dict(schema='d2-q10-cross-compiler-audit-v2', status='PASS', complete=not pending,
                   common_partition_sha256=PARTITION_PIN, full_physical_authority_sha256=PHYSICAL_PIN,
                   engaging_plan_sha256=E_PIN, apple_plan_sha256=sha(m_path/'plan.json'),
                   compared_parts=compared, pending_parts=pending,
                   compared_parents=sum(v['parents'] for v in compared), auditor_sha256=sha(Path(__file__)),
                   scope='Existing independent ELF/GNU and Mach-O/Apple builds compared without new enumeration. Every block count and sorted target class agrees. Each physical witness is independently checked and its actual cubic invariant replayed against the pinned complete catalogue invariant; alternative representatives and raw differences are preserved separately. Exact unit costs are (30,11,11). Final global three-scan classification admission remains a separate proof.')
    target = out/('complete.json' if not pending else 'progress.json')
    if not pending and target.exists():
        need(read(target) == summary, 'Completed cross-compiler proof changed')
    else:
        temporary = target.with_suffix('.writing')
        temporary.write_text(json.dumps(summary, indent=2)+'\n')
        temporary.replace(target)
    print(json.dumps(dict(status='PASS', complete=not pending, parts=len(compared), parents=summary['compared_parents'],
                          pending=pending, receipt=str(target), sha256=sha(target))))

if __name__ == '__main__':
    main()
