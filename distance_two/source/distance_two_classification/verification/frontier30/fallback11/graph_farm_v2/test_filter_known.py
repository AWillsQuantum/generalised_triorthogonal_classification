"""Real positive-map worklist control and coherently rebound hostile inputs."""
import copy
import json
from pathlib import Path

import filter_known as worker
from prepare import D2, HERE, read, save, sha
from resolve import image


def main():
    output = HERE/'known-filter-controls-v1'
    output.mkdir(exist_ok=False)
    packet = D2/'staging/q11-graph-farm-v2-0085c4b860fc2c0d/queries.json'
    positive = HERE.parent/'known-wave4/positive-v2.json'
    assert sha(packet) == '32c0480883c70d091862ecdcf8339c190480ecf2ad23966609b3d68b5b005398'
    assert sha(positive) == '8201cac246ed2777da8952057141dca189b4e5aa1681c466deb185d807876edf'
    proof = read(positive)
    original = read(packet)
    result = worker.filter_packet(packet, sha(packet), positive, sha(positive), output/'queries.json')
    filtered = read(output/'queries.json')
    words = {tuple(q['words']) for q in original['queries']}
    matched = words & {tuple(v['raw']) for v in proof['positive_maps']}
    assert {tuple(q['words']) for q in filtered['queries']} == words-matched
    assert [q['query_id'] for q in filtered['queries']] == list(range(len(filtered['queries'])))
    by_words = {tuple(q['words']): q for q in original['queries']}
    for q in filtered['queries']:
        old = dict(by_words[tuple(q['words'])], query_id=q['query_id'])
        assert old == q
    failures = []
    for kind in ('bad-basis', 'wrong-invertible-map', 'unknown-target', 'duplicate-raw',
                 'unbound-packet', 'wrong-source', 'physical-words-mismatch'):
        folder = output/kind
        folder.mkdir()
        value = copy.deepcopy(proof)
        source = packet
        if kind == 'bad-basis':
            value['positive_maps'][0]['basis'][0] = 0
        elif kind == 'wrong-invertible-map':
            record = value['positive_maps'][0]
            changed = False
            for i in range(11):
                for j in range(11):
                    if i == j:
                        continue
                    basis = list(record['basis'])
                    basis[i] ^= basis[j]
                    if image(11, record['raw'], basis) != record['target']:
                        record['basis'] = basis
                        changed = True
                        break
                if changed:
                    break
            assert changed
        elif kind == 'unknown-target':
            value['positive_maps'][0]['target'] = [0, 0, 0, 0]
        elif kind == 'duplicate-raw':
            value['positive_maps'].append(copy.deepcopy(value['positive_maps'][0]))
        elif kind == 'unbound-packet':
            value['inputs'] = {}
        elif kind == 'wrong-source':
            value['source_sha256'] = '0'*64
        else:
            source = folder/'physical-queries.json'
            altered = copy.deepcopy(original)
            altered['queries'][0]['rows'][0] ^= 1
            save(source, altered)
            value['inputs'][str(source.relative_to(D2))] = sha(source)
        claim = folder/'positive.json'
        save(claim, value)
        try:
            worker.filter_packet(source, sha(source), claim, sha(claim), folder/'queries.json')
        except (AssertionError, ValueError):
            failures.append(kind)
        else:
            raise AssertionError('Accepted '+kind)
        assert not (folder/'queries.json').exists()
    audit = dict(schema='d2-q11-known-basis-worklist-filter-controls-v1', status='PASS',
                 actual_packet_sha256=sha(packet), actual_positive_receipt_sha256=sha(positive),
                 exact_residual_words_and_original_witnesses=True,
                 source_sha256=sha(HERE/'filter_known.py'), tester_sha256=sha(Path(__file__)),
                 result=result, rejected=failures,
                 scope='Positive execution-worklist filtering only; no physical or output census change.')
    save(output/'audit.json', audit)
    print(json.dumps(audit), flush=True)


if __name__ == '__main__':
    main()
