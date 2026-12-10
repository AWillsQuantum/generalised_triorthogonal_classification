"""Exercise direct positive hints against five authentic locally recorded graph anchors."""
import copy
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile

from graph_batch import NATIVE, write
from resolve import HERE, ROOT, ROWS, WORDS, read, sha, moments
from reuse_maps import seed
from seed_graphs import augment, checked_graphs


def main():
    reference = ROOT/'verification/unit_native_output/early28-fallback-control'
    groups = reference/'groups/groups.json'
    physical = reference/'logical-u32be.bin'
    published = reference/'fallback/resolution.json'
    assert sha(published) == '675c374323996b4a1ea17415d0d8428b9bb21016399eb8b6fac612bb6858b8fe'
    original_db = reference/'resolved/resolutions.sqlite'
    assert sha(original_db) == read(published)['per_ordinal_basis_database_sha256']
    original = ROOT/'staging/fallback11-check-10bbd7aa851eee94'
    faults = []
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tmp = Path(tmp)
        stage = tmp/'fixture'
        stage.mkdir()
        for path in (original/NATIVE,original/(NATIVE+'.build.json'),HERE/'graph_batch.py',ROOT/'verification/unit_native_output/codec.py'):
            os.link(path,stage/path.name)
        with sqlite3.connect(f'file:{original_db}?mode=ro',uri=True) as conn, physical.open('rb') as source:
            pairs = []
            for index,content in conn.execute('SELECT ordinal,result FROM anchors ORDER BY ordinal'):
                source.seek(ROWS.size*index)
                rows = list(ROWS.unpack(source.read(ROWS.size)))
                pairs.append((dict(index=index,rows=rows,words=moments(rows)),json.loads(content)))
        assert len(pairs) == 5
        write(stage/'queries.json',dict(schema='d2-q11-positive-graph-queries-v1',queries=[q for q,_ in pairs]))
        write(stage/'manifest.json',{path.name:sha(path) for path in stage.iterdir()})
        pin = sha(stage/'manifest.json')
        batch = dict(schema='d2-q11-positive-pairing-graphs-v1',status='PASS',manifest_sha256=pin,
                     queries_sha256=sha(stage/'queries.json'),records=[dict(manifest_sha256=pin,query=q,graph=g) for q,g in pairs])
        target = tmp/'graphs.json'
        write(target,batch)
        graph_pin = sha(target)
        base = tmp/'base'
        seed(groups,sha(groups),physical,[],base)
        cache = tmp/'maps'
        receipt = augment(groups,sha(groups),physical,base,cache,stage,pin,target,graph_pin)
        assert receipt['direct_matching_ordinals'] == receipt['direct_inserted_maps'] == 5
        for name in ('wrong manifest','wrong graph pin','missing graph','different physical row','singular basis','false canonical words'):
            data = copy.deepcopy(batch)
            if name == 'missing graph':
                data['records'].pop()
            if name == 'different physical row':
                data['records'][0]['query']['rows'][0] ^= 1
            if name == 'singular basis':
                basis = data['records'][0]['graph']['witness']['basis_in_logical_rows']
                basis[0] = basis[1]
            if name == 'false canonical words':
                data['records'][0]['graph']['output_words'][0] ^= 1
            write(target,data)
            try:
                checked_graphs(stage,'0'*64 if name=='wrong manifest' else pin,target,
                               '0'*64 if name=='wrong graph pin' else sha(target))
            except (AssertionError,ValueError):
                faults.append(name)
            else:
                raise AssertionError(name)
        subprocess.run([sys.executable,'-B',str(HERE/'preseed_parallel.py'),str(groups),str(physical),str(cache),
                        '--groups-sha256',sha(groups),'--workers','2'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable,'-B',str(HERE/'resolve.py'),'--groups',str(groups),'--expected-sha256',
                        sha(groups),str(physical),str(cache)],check=True,stdout=subprocess.DEVNULL)
        with sqlite3.connect(cache/'resolutions.sqlite') as db, sqlite3.connect(f'file:{original_db}?mode=ro',uri=True) as gold:
            query='SELECT o.ordinal,o.raw,m.canonical FROM occurrences o JOIN maps m ON o.raw=m.raw ORDER BY o.ordinal'
            actual=list(db.execute(query))
            assert len(actual)==28 and actual==list(gold.execute(query))
        check = dict(status='PASS',genuine_local_anchors=5,ordinals_recovered=28,rejected=faults,
                     scope='Integration fixture reuses five genuine Mac canonical graph records and the pinned Perlmutter executable identity. Actual remote graph output acquires its own hashed harvest before production use.',
                     sources={p.name:sha(p) for p in (HERE/'graph_batch.py',HERE/'seed_graphs.py',Path(__file__))})
        write(HERE/'direct-graph-cohort/integration-controls.json',check)
        print(json.dumps(check),flush=True)


if __name__ == '__main__':
    main()
