"""Add checked positive Perlmutter maps to a private warm-start database."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from graph_batch import NATIVE, validate
from resolve import BASIS, HERE, PRIOR, PRIOR_SHA, ROOT, ROWS, WORDS, image, moments, rank, read, sha, supported_indices

ORIGINAL_MANIFEST = '10bbd7aa851eee94cbb0fdd16a2213e44b910061423926a3a5309504a212942d'


def checked_graphs(stage, manifest_pin, graphs, graph_pin):
    manifest = stage/'manifest.json'
    assert sha(manifest) == manifest_pin and sha(graphs) == graph_pin
    files = read(manifest)
    assert set(files) == {NATIVE, NATIVE+'.build.json', 'queries.json', 'graph_batch.py', 'codec.py'}
    assert all(sha(stage/p) == pin for p,pin in files.items())
    original = ROOT/'staging/fallback11-check-10bbd7aa851eee94/manifest.json'
    assert sha(original) == ORIGINAL_MANIFEST
    for name in (NATIVE, NATIVE+'.build.json'):
        assert files[name] == read(original)[name]
    assert files[NATIVE] == read(stage/(NATIVE+'.build.json'))['binary_sha256']
    assert files['graph_batch.py'] == sha(HERE/'graph_batch.py')
    assert files['codec.py'] == sha(ROOT/'verification/unit_native_output/codec.py')
    source = read(stage/'queries.json')
    batch = read(graphs)
    assert source['schema'] == 'd2-q11-positive-graph-queries-v1'
    assert batch['schema'] == 'd2-q11-positive-pairing-graphs-v1' and batch['status'] == 'PASS'
    assert batch['manifest_sha256'] == manifest_pin and batch['queries_sha256'] == files['queries.json']
    by_rows = {}
    for query,record in zip(source['queries'],batch['records'],strict=True):
        assert record['manifest_sha256'] == manifest_pin and record['query'] == query
        graph = record['graph']
        validate(query,graph)
        physical = tuple(query['rows'])
        assert physical not in by_rows
        by_rows[physical] = graph
    return by_rows


def augment(groups, groups_pin, physical, base, destination, stage, manifest_pin, graphs, graph_pin):
    assert __debug__ and not destination.exists() and sha(PRIOR) == PRIOR_SHA
    proof = read(groups)
    assert sha(groups) == groups_pin and sha(physical) == proof['physical_ordinal_scope']['input_sha256']
    assert physical.stat().st_size == ROWS.size*proof['records']
    maps = checked_graphs(stage,manifest_pin,graphs,graph_pin)
    earlier = read(base/'warm-start.json')
    assert earlier['status'] == 'PASS' and earlier['target_groups_sha256'] == groups_pin
    assert earlier['physical_sha256'] == proof['physical_ordinal_scope']['input_sha256']
    assert earlier['initial_database_sha256'] == sha(base/'resolutions.sqlite')
    prior = {WORDS.pack(*r['output_words']) for tag,r in read(PRIOR)['classes'].items() if tag.startswith('fallback-')}
    assert len(prior) == 43
    count = matched = inserted = 0
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        work = Path(tmp)/'maps'
        work.mkdir()
        shutil.copyfile(base/'resolutions.sqlite',work/'resolutions.sqlite')
        shutil.copyfile(base/'warm-start.json',work/'earlier-warm-start.json')
        with closing(sqlite3.connect(work/'resolutions.sqlite')) as db, db, physical.open('rb') as stream:
            for index in supported_indices(groups):
                count += 1
                stream.seek(index*ROWS.size)
                rows = ROWS.unpack(stream.read(ROWS.size))
                graph = maps.get(rows)
                if graph is None:
                    continue
                matched += 1
                raw = WORDS.pack(*moments(rows))
                canonical = WORDS.pack(*graph['output_words'])
                basis = graph['witness']['basis_in_logical_rows']
                assert rank(basis) == 11 and image(11,WORDS.unpack(raw),basis) == graph['output_words']
                previous = db.execute('SELECT canonical FROM maps WHERE raw=?',(raw,)).fetchone()
                if previous:
                    assert previous[0] == canonical
                else:
                    db.execute('INSERT INTO maps VALUES(?,?,?,?)',
                               (raw,canonical,BASIS.pack(*basis),'perlmutter_exact_physical_graph'))
                    inserted += 1
                if canonical not in prior:
                    db.execute('INSERT INTO anchors VALUES(?,?,?) ON CONFLICT(canonical) DO UPDATE '
                               'SET ordinal=excluded.ordinal,result=excluded.result WHERE excluded.ordinal<anchors.ordinal',
                               (canonical,index,json.dumps(graph)))
            assert count == proof['unsupported']
            total_maps = db.execute('SELECT count(*) FROM maps').fetchone()[0]
            total_anchors = db.execute('SELECT count(*) FROM anchors').fetchone()[0]
        receipt = dict(earlier, schema='d2-q11-positive-graph-warm-start-v1', exact_tensor_maps=total_maps,
                       new_graph_anchors_for_frozen_replay=total_anchors, initial_database_sha256=sha(work/'resolutions.sqlite'),
                       earlier_receipt_sha256=sha(work/'earlier-warm-start.json'), direct_queries=len(maps),
                       direct_matching_ordinals=matched, direct_inserted_maps=inserted, direct_manifest_sha256=manifest_pin,
                       direct_graphs_sha256=graph_pin, direct_importer_sha256=sha(Path(__file__)))
        (work/'warm-start.json').write_text(json.dumps(receipt,indent=2)+'\n')
        work.rename(destination)
    return receipt
