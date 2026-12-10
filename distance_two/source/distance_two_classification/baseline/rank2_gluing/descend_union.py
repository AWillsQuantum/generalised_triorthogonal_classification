"""Bounded exact projective descent with maximal-parent injection at every rank.

This produces complete NONALTERNATING projective flags, not an isotropic census.
The domain pin admits independently audited maximal seeds. All children of the
current union are generated; new maximal seeds are added at their own physical
dimension. Alternating children cannot have nonalternating descendants.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import islice
import json
from math import comb, factorial, prod
import os
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2 / 'baseline/staged_production'))
import process_control
from algebra import rank, intrinsic


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def packed(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def read(path):
    return json.loads(Path(path).read_bytes())


def publish(path, value):
    data = packed(value)
    if path.exists():
        assert path.read_bytes() == data, 'Immutable publication differs: ' + str(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp-' + str(os.getpid()))
    tmp.write_bytes(data)
    tmp.replace(path)


def stream(path):
    with path.open() as f:
        for line in f:
            yield json.loads(line)


def body(record):
    return {name: record[name] for name in
            ('key', 'logical_rows', 'automorphism_order', 'orbit_size')}


def physical(record, n, H, k, support):
    L = record['logical_rows']
    assert len(L) == k and all(type(x) is int and 0 <= x < 1 << n for x in L)
    assert rank(H + L) == k + 2
    assert all((h & a & b).bit_count() % 2 == 0 for h in H for a in H + L for b in H + L)
    assert len({sum((row >> j & 1) << i for i, row in enumerate(H + L)) for j in range(n)}) == n
    assert record['automorphism_order'] > 0 and record['orbit_size'] > 0
    assert record['automorphism_order'] * record['orbit_size'] == support
    # At full-support rank two, every row is even. Hence B is alternating,
    # and the cubic tensor is alternating precisely when B is zero.
    assert all(v.bit_count() % 2 == 0 for v in L)
    B = rank([sum(((a & b).bit_count() % 2) << j for j, b in enumerate(L)) for a in L])
    assert B % 2 == 0
    return B


def check_footer(footer, records, inputs, support):
    assert footer['kind'] == 'projective_complete'
    assert footer['input_orbits'] == footer['input_projective_orbits'] == inputs['input_count']
    assert footer['input_projective_mass'] == inputs['input_weight']
    assert footer['distinct_projective_orbits'] == len(records)
    assert footer['support_order'] == support
    assert len({tuple(r['key']) for r in records}) == len(records)
    assert all(r['kind'] == 'projective_orbit' for r in records)


def run_shard(a, group, parent_pin, k, start, parents, support):
    data = ''.join(' '.join(map(str, r['logical_rows'])) + '\n' for r in parents)
    identity = dict(worker_sha256=a.worker_sha, worker_build_sha256=a.build_sha,
                    parent_ledger_sha256=parent_pin['ledger_sha256'],
                    parent_proof_sha256=parent_pin['proof_sha256'],
                    n=30, parent_k=k+1, check_rows=group['check_rows'],
                    global_parent_start=start, global_parent_end=start+len(parents),
                    global_parent_count=parent_pin['count'], input_count=len(parents),
                    input_weight=sum(r['orbit_size'] for r in parents),
                    input_sha256=hashlib.sha256(data.encode()).hexdigest())
    path = a.output / f'q{k:02}-shards' / f'parents-{start:09}.json'
    if path.exists():
        value = read(path)
        assert value['schema'] == 'd2-rank2-projective-down-shard-v1' and value['inputs'] == identity
        check_footer(value['footer'], value['records'], identity, support)
        return path, value
    command = [str(a.worker), 'down', '30', str(k+1), *map(str, group['check_rows'])]
    if sys.platform.startswith('linux'):
        command = [sys.executable, str(D2/'baseline/projective_intervals/resource_runner.py'), str(a.worker_mib), *command]
    started = time.monotonic()
    process = process_control.start(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, separate_group=True)
    try:
        output, error = process.communicate(input=data, timeout=a.seconds)
        if process.returncode:
            raise RuntimeError(error[-4000:])
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        process_control.finished(process)
    rows = [json.loads(line) for line in output.splitlines()]
    footer = rows.pop()
    check_footer(footer, rows, identity, support)
    value = dict(schema='d2-rank2-projective-down-shard-v1', inputs=identity,
                 records=rows, footer=footer, elapsed_seconds=time.monotonic()-started)
    publish(path, value)
    return path, value


def ranges(parents, chunk):
    iterator = iter(parents)
    start = 0
    while rows := list(islice(iterator, chunk)):
        yield start, rows
        start += len(rows)


def level(a, group, seeds, parent_pin, k, support):
    ledger = a.output/f'q{k:02}-flags.jsonl'
    raw = a.output/f'q{k:02}-raw.jsonl'
    proof_path = a.output/f'q{k:02}-proof.json'
    identity = dict(seed_domain_sha256=a.domain_sha256, check_space_id=group['check_space_id'],
                    n=30, r=2, k=k, check_rows=group['check_rows'], parent=parent_pin,
                    seeds={s['proof']:s['proof_sha256'] for s in seeds},
                    native_sha256=a.worker_sha, native_build_sha256=a.build_sha,
                    source_sha256=a.sources)
    if proof_path.exists():
        proof = read(proof_path)
        assert proof['schema']=='d2-rank2-complete-nonalternating-descent-level-v1' and proof['inputs']==identity
        assert sha(ledger)==proof['ledger_sha256'] and sha(raw)==proof['raw_sha256']
        # Native shard identity and file hashes remain available for audit.
        assert all(sha(a.output/name)==digest for name,digest in proof['shards'].items())
        return dict(ledger=ledger.name, ledger_sha256=sha(ledger), proof=proof_path.name,
                    proof_sha256=sha(proof_path), count=proof['nonalternating_orbits'])
    started=time.monotonic()
    database=a.output/f'q{k:02}-merge.tmp.sqlite'
    # This is a disposable merge workspace; immutable native shards are reused.
    if database.exists(): database.unlink()
    con=sqlite3.connect(database)
    con.execute('PRAGMA journal_mode=OFF')
    con.execute('PRAGMA synchronous=OFF')
    con.execute('PRAGMA cache_size=-32768')
    con.execute('CREATE TABLE children(key BLOB PRIMARY KEY, body BLOB, aut TEXT, weight TEXT) WITHOUT ROWID')
    inserted=0
    def add(record):
        nonlocal inserted
        r=body(record)
        key=b''.join(struct.pack('>Q', v) for v in r['key'])
        assert key
        cursor=con.execute('INSERT OR IGNORE INTO children VALUES(?,?,?,?)',
                           (key,packed(r),str(r['automorphism_order']),str(r['orbit_size'])))
        if cursor.rowcount:
            inserted+=1
            assert inserted<=a.maximum_children, 'Explicit merged-child count bound exceeded'
        else:
            aut,weight=con.execute('SELECT aut,weight FROM children WHERE key=?',(key,)).fetchone()
            assert int(aut)==r['automorphism_order'] and int(weight)==r['orbit_size']
    shard_hashes={}; coverage=[]; visited=incidence=admissible=0; end=0
    if parent_pin is not None:
        parent_path=a.output/parent_pin['ledger']
        assert sha(parent_path)==parent_pin['ledger_sha256'] and sha(a.output/parent_pin['proof'])==parent_pin['proof_sha256']
        work=iter(ranges(stream(parent_path), a.chunk_parents))
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            while batch:=list(islice(work, 2*a.workers)):
                for (start,parents),(path,value) in zip(batch,pool.map(lambda pair:run_shard(a,group,parent_pin,k,*pair,support),batch),strict=True):
                    assert start==end
                    end=start+len(parents)
                    coverage.append([start,end]); shard_hashes[str(path.relative_to(a.output))]=sha(path)
                    footer=value['footer'];visited+=footer['visited_child_orbits'];incidence+=footer['weighted_incidence'];admissible+=footer['admissible_functionals']
                    for record in value['records']: add(record)
                con.commit()
                assert database.stat().st_size<=a.maximum_disk_gib*1024**3, 'Explicit merge-disk bound exceeded'
        assert end==parent_pin['count']
    seed_count=0
    for item in sorted(seeds,key=lambda s:s['t']):
        path=D2/item['proof'];assert sha(path)==item['proof_sha256'];seed=read(path)
        assert seed['task']['k']==k and seed['task']['check_rows']==group['check_rows']
        assert seed['support_order']==support and len(seed['orbits'])==item['representatives']
        for record in seed['orbits']: add(record);seed_count+=1
    con.commit()
    selected=weighted=alternating=alternating_weight=0;hist={}
    ledger_tmp=ledger.with_suffix('.jsonl.tmp');raw_tmp=raw.with_suffix('.jsonl.tmp')
    with ledger_tmp.open('wb') as flags,raw_tmp.open('wb') as candidates:
        for (data,) in con.execute('SELECT body FROM children ORDER BY key'):
            record=json.loads(data);B=physical(record,30,group['check_rows'],k,support)
            if not B:
                alternating+=1;alternating_weight+=record['orbit_size'];continue
            selected+=1;weighted+=record['orbit_size'];hist[str(B)]=hist.get(str(B),0)+1
            flags.write(packed(record));q=intrinsic(record['logical_rows']);assert q>0
            candidates.write(packed(dict(kind='raw_candidate',n=30,k=k,r=2,check_rows=group['check_rows'],logical_rows=record['logical_rows'],intrinsic_k=q,d_Z=2,error_coefficient=sum(comb(m,2) for m in group['fibres']),orbit_size=record['orbit_size'])))
    con.close()
    ledger_tmp.replace(ledger);raw_tmp.replace(raw)
    proof=dict(schema='d2-rank2-complete-nonalternating-descent-level-v1',status='PASS',inputs=identity,
               exact_distance=2,complete_nonalternating_projective_level=True,full_isotropic_census=False,
               maximal_seed_injections=seed_count,parent_ranges=coverage,shards=shard_hashes,
               visited_child_orbits=visited,admissible_functionals=admissible,weighted_incidence=incidence,
               union_projective_orbits=inserted,alternating_orbits_discarded=alternating,
               alternating_weight_discarded=alternating_weight,nonalternating_orbits=selected,
               weighted_nonalternating=weighted,common_rank_histogram=hist,
               ledger_sha256=sha(ledger),raw_sha256=sha(raw),elapsed_seconds=time.monotonic()-started,
               scope='Exact full marked-key union of every projective child of the prior nonalternating level, followed by every complete maximal seed at this dimension. Zero common form descendants are alternating and cannot lead to nonalternating lower flags; they are counted separately and discarded. No raw isotropic census is asserted.')
    publish(proof_path,proof)
    database.unlink()
    print(k,selected,weighted,seed_count,proof['elapsed_seconds'],flush=True)
    return dict(ledger=ledger.name,ledger_sha256=sha(ledger),proof=proof_path.name,proof_sha256=sha(proof_path),count=selected)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path);p.add_argument('check_space_id');p.add_argument('output',type=Path)
    p.add_argument('--domain-sha256',required=True);p.add_argument('--minimum-k',type=int,default=4)
    p.add_argument('--worker',type=Path,default=HERE/'projective_native/build/worker')
    p.add_argument('--workers',type=int,default=2);p.add_argument('--chunk-parents',type=int,default=64)
    p.add_argument('--worker-mib',type=int,default=2048);p.add_argument('--seconds',type=int,default=300)
    p.add_argument('--maximum-children',type=int,default=5000000);p.add_argument('--maximum-disk-gib',type=int,default=64)
    a=p.parse_args();assert __debug__ and a.workers>0 and a.chunk_parents>0 and 1<=a.minimum_k<=13
    assert a.seconds>0 and a.worker_mib>0 and a.maximum_children>0 and a.maximum_disk_gib>0
    assert sha(a.domain)==a.domain_sha256
    domain=read(a.domain);assert domain['schema']=='d2-complete-rank2-nonalternating-maximal-seed-domain-v1' and domain['status']=='PASS' and domain['n']==30
    group=next(g for g in domain['groups'] if g['check_space_id']==a.check_space_id)
    a.worker=a.worker.resolve();a.output=a.output.resolve();a.output.mkdir(parents=True,exist_ok=True)
    a.worker_sha=sha(a.worker);a.build_sha=sha(a.worker.with_suffix('.build.json'))
    build=read(a.worker.with_suffix('.build.json'));assert build['binary_sha256']==a.worker_sha
    assert build['schema']=='d2-rank2-projective-down-build-v1'
    for name,digest in build['inputs']['sources'].items():
        assert sha(D2.parent/name)==digest, 'Changed compiled source: '+name
    a.sources={str(path.relative_to(D2)):sha(path) for path in (Path(__file__).resolve(),HERE/'algebra.py',D2/'baseline/staged_production/process_control.py',D2/'baseline/projective_intervals/resource_runner.py')}
    support=prod(factorial(m) for m in group['fibres'])*prod(factorial(group['fibres'].count(m)) for m in set(group['fibres']))
    process_control.install_handlers();parent=None;levels={}
    for k in range(13,a.minimum_k-1,-1):
        seeds=[s for s in group['strata'] if s['k']==k]
        parent=level(a,group,seeds,parent,k,support);levels[str(k)]=parent
    publish(a.output/f'publication-k{a.minimum_k:02}-through13.json',dict(schema='d2-rank2-complete-nonalternating-descent-v1',status='PASS',seed_domain_sha256=a.domain_sha256,check_space_id=a.check_space_id,minimum_k=a.minimum_k,maximum_k=13,levels=levels,source_sha256=a.sources,native_sha256=a.worker_sha,native_build_sha256=a.build_sha,scope='Complete nonalternating projective flags in this physical-dimension interval. Tensor equivalence, widths and Pareto classification remain separate.'))


if __name__=='__main__':main()
