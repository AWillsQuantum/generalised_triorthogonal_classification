"""Compare Perlmutter pairing graphs with the published cohort at the original ordinals."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time

from graph_batch import check_rows
from resolve import HERE, PRIOR, PRIOR_SHA, ROOT, ROWS, WORDS, atomic_json, label, moments, read, sha
from seed_graphs import checked_graphs


def compare(reg, registration_pin, groups, groups_pin, publication, output, watch):
    assert __debug__ and sha(reg) == registration_pin
    job = read(reg)
    stage = ROOT/'staging'/job['stage']
    result = ROOT/'results/perlmutter'/job['stage']
    for path in (result/'availability.json', publication):
        while not path.is_file():
            if not watch:
                raise FileNotFoundError(path)
            time.sleep(45)
    authority = read(result/'availability.json')
    assert authority['status'] == 'PASS' and authority['registration_sha256'] == registration_pin
    assert authority['manifest_sha256'] == job['manifest_sha256']
    graphs = checked_graphs(stage,job['manifest_sha256'],result/'graphs.json',authority['graphs_sha256'])
    source = read(stage/'queries.json')
    gp = read(groups)
    pub = read(publication)
    assert sha(groups) == groups_pin == pub['groups_sha256']
    assert pub['status'] == 'PASS' and pub['complete_for_unsupported_domain'] and pub['unsupported_physical'] == gp['unsupported']
    assert pub['physical_domain'] == gp['physical_ordinal_scope']
    assert sha(HERE/'publish.py') == pub['verifier_sha256']
    assert source['physical_sha256'] == gp['physical_ordinal_scope']['input_sha256']
    fixed = ROOT/'data/unit30-q11-positive-cohort/q11-logical-u32be.bin'
    assert sha(fixed) == source['physical_sha256']
    db = (ROOT/pub['per_ordinal_basis_database']).resolve()
    assert db.is_relative_to(ROOT) and sha(db) == pub['per_ordinal_basis_database_sha256']
    stream = publication.parent/pub['records']['file']
    assert sha(stream) == pub['records']['sha256'] and sha(PRIOR) == PRIOR_SHA
    published_ids = {json.loads(row)['output_id'] for row in stream.read_bytes().splitlines()}
    prior_ids = {r['output_id'] for key,r in read(PRIOR)['classes'].items() if key.startswith('fallback-')}
    matches = Counter()
    with closing(sqlite3.connect(f'file:{db}?mode=ro',uri=True)) as con, fixed.open('rb') as physical:
        for q in source['queries']:
            physical.seek(ROWS.size*q['index'])
            rows = ROWS.unpack(physical.read(ROWS.size))
            check_rows(rows)
            assert list(rows) == q['rows'] and moments(rows) == q['words']
            graph = graphs[rows]
            raw,canonical = con.execute('SELECT o.raw,m.canonical FROM occurrences o '
                'JOIN maps m ON o.raw=m.raw WHERE o.ordinal=?',(q['index'],)).fetchone()
            assert raw == WORDS.pack(*q['words']) and canonical == WORDS.pack(*graph['output_words'])
            name = label(graph['output_words'])
            assert name in published_ids
            matches[name] += 1
    assert sum(matches.values()) == len(graphs) == job['unique_queries']
    evidence = dict(status='PASS',scope='Selected positive cohort ordinals only. Each original Perlmutter graph equals the independently published local output at the same physical ordinal.',
                    registration_sha256=registration_pin,graphs_sha256=authority['graphs_sha256'],
                    groups_sha256=groups_pin,cohort_publication_sha256=sha(publication),
                    checked_physical_ordinals=sum(matches.values()),distinct_ids=len(matches),
                    earlier_classes=len(set(matches)&prior_ids),new_classes=len(set(matches)-prior_ids),
                    verifier_sha256=sha(Path(__file__)))
    if output.is_file():
        assert read(output) == evidence
    else:
        atomic_json(output,evidence)
    return evidence


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('registration',type=Path)
    p.add_argument('registration_sha256')
    p.add_argument('groups',type=Path)
    p.add_argument('groups_sha256')
    p.add_argument('publication',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--watch',action='store_true')
    a=p.parse_args()
    print(json.dumps(compare(a.registration,a.registration_sha256,a.groups,a.groups_sha256,a.publication,a.output,a.watch)),flush=True)
