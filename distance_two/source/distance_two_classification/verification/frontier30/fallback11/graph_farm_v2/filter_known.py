"""Remove only explicitly replayed known-output maps from a positive graph worklist.

This is an execution optimization. It does not remove any physical row from the
complete normalization or final classification, nor claim absent equivalences.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

from prepare import D2, HERE, package, read, save, sha

sys.path.insert(0, str(HERE.parent))
from known_bases import COHORT_PIN, PRIOR_SHA, known_outputs, verified_map
from resolve import moments


def filter_packet(packet, packet_pin, positive, positive_pin, destination):
    assert sha(packet) == packet_pin and sha(positive) == positive_pin
    original = read(packet)
    proof = read(positive)
    assert original['schema'] == 'd2-q11-sparse-graph-queries-v2'
    assert original['purpose'] == 'fresh-positive-fallback-maps'
    assert original['complete_physical_domain'] is False
    assert proof['schema'] == 'd2-known-q11-positive-bases-v1' and proof['status'] == 'PASS'
    assert proof['prior_sha256'] == PRIOR_SHA and proof['cohort_sha256'] == COHORT_PIN
    assert proof['source_sha256'] == sha(HERE.parent/'known_bases.py')
    authorized = False
    for name, pin in proof['inputs'].items():
        path = (D2/name).resolve()
        assert path.is_relative_to(D2) and sha(path) == pin
        if path == packet.resolve() and pin == packet_pin:
            authorized = True
        if path.name.endswith('-regular.json'):
            registration = read(path)
            assert registration['schema'] == 'd2-q11-positive-graph-farm-submission-v2'
            assert registration['registered'] is True
            stage = D2/'staging'/registration['snapshot']
            assert sha(stage/'manifest.json') == registration['manifest_sha256']
            manifest = read(stage/'manifest.json')
            assert sha(stage/'queries.json') == manifest['files']['queries.json']
            if manifest['files']['queries.json'] == packet_pin:
                authorized = True
    assert authorized, 'Positive receipt does not bind this exact original query packet'
    known = known_outputs()
    maps = {}
    for value in proof['positive_maps']:
        raw, target, basis = (tuple(value[k]) for k in ('raw', 'target', 'basis'))
        assert raw not in maps and target in known
        verified_map(raw, target, basis)
        maps[raw] = value
    original_words = set()
    retained = []
    omitted = []
    for index, query in enumerate(original['queries']):
        assert query['query_id'] == index
        raw = tuple(query['words'])
        assert moments(query['rows']) == query['words']
        assert raw not in original_words
        original_words.add(raw)
        if raw in maps:
            omitted.append(dict(original_query_id=index, **maps[raw]))
        else:
            retained.append(dict(query, query_id=len(retained)))
    assert len(retained) + len(omitted) == len(original['queries'])
    result = copy.deepcopy(original)
    result['queries'] = retained
    result['known_basis_worklist_filter'] = dict(
        schema='d2-q11-known-basis-positive-worklist-filter-v1',
        original_packet=str(packet.resolve().relative_to(D2)),
        original_packet_sha256=packet_pin,
        positive_receipt=str(positive.resolve().relative_to(D2)),
        positive_receipt_sha256=positive_pin,
        original_queries=len(original['queries']),
        retained_queries=len(retained),
        omitted_known_queries=omitted,
        source_sha256={str(p.relative_to(D2)): sha(p) for p in (
            Path(__file__).resolve(), HERE/'prepare.py', HERE.parent/'known_bases.py',
            HERE.parent/'resolve.py', D2/'verification/unit_mid/output/algebra.py')},
        scope='Only graph execution is omitted for explicit invertible maps to certified outputs. All physical records remain in the complete collector and final gate.')
    save(destination, result)
    return dict(original_queries=len(original['queries']), retained_queries=len(retained),
                known_queries=len(omitted), packet_sha256=sha(destination))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('packet', type=Path)
    p.add_argument('packet_sha256')
    p.add_argument('positive', type=Path)
    p.add_argument('positive_sha256')
    p.add_argument('output', type=Path)
    p.add_argument('--package', action='store_true')
    a = p.parse_args()
    result = filter_packet(a.packet, a.packet_sha256, a.positive, a.positive_sha256, a.output)
    if a.package and result['retained_queries']:
        result['package'] = package(a.output)
    print(json.dumps(result), flush=True)
