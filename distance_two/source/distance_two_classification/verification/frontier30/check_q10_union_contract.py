"""Stream the actual certified q10 publication through both frozen union readers."""
import itertools
import json
from pathlib import Path
import time

import union_contract as producer
import union_audit_v2 as independent


def main():
    started = time.monotonic()
    root = producer.D
    certificate = root/'results/alternating10-through30/certification.json'
    presentation = certificate.parent/'publication.json'
    assert producer.sha(certificate) == 'e377634144367dfcc8db2f005772eca548b43e8b87d42fee4e1b6dd2de26c2ec'
    c = producer.read(certificate)
    pub = producer.read(presentation)
    assert pub['certification_sha256'] == producer.sha(certificate)
    assert producer.sha(certificate.parent/c['table']) == c['table_sha256']
    assert producer.sha(certificate.parent/pub['csv']) == pub['csv_sha256']
    witness = root/c['witnesses_and_prior_aliases']
    positive = producer.read(witness/'positives.json')
    evidence = [certificate, presentation, certificate.parent/c['table'],
                certificate.parent/pub['csv']]
    for name in ('positives.json', 'independent.json', 'prior-aliases.json', positive['file']):
        path = witness/name
        assert producer.sha(path) == c['evidence'][str(path.relative_to(root))]
        evidence.append(path)
    entry = dict(role='alternating10', certificate=str(certificate.relative_to(root)),
                 certificate_sha256=producer.sha(certificate), format='q10_official_minima',
                 publication_sha256=producer.sha(presentation))
    missing = object()
    total = prior = new = 0
    for left, right in itertools.zip_longest(
            producer.sector_rows(dict(entry=entry, certificate=c)),
            independent.source_rows(entry, c), fillvalue=missing):
        assert left is not missing and right is not missing and left == right
        assert (left['intrinsic_k'], left['d_Z'], left['N'], left['w']) == (10, 2, 11, 11)
        total += 1
        prior += left['n'] < 30
        new += left['n'] == 30
    assert total == pub['rows'] == c['classes']
    output = Path(__file__).with_name('q10-union-contract-control.json')
    assert not output.exists()
    source = [Path(__file__), Path(producer.__file__), Path(independent.__file__)]
    value = dict(schema='d2-final-union-actual-q10-reader-control-v1', status='PASS',
                 rows=total, prior_rows=prior, length30_rows=new,
                 exact_full_scientific_dictionary_equality=True,
                 official_csv_every_row_replayed=True,
                 files={str(p.relative_to(root)): producer.sha(p) for p in evidence+source},
                 seconds=time.monotonic()-started,
                 scope='Actual certified q10 source compatibility only. The complete four-sector publication remains gated on all certificates.')
    output.write_text(json.dumps(value, indent=2)+'\n')
    print(json.dumps(dict(status='PASS', rows=total, seconds=value['seconds'],
                          audit_sha256=producer.sha(output))), flush=True)


if __name__ == '__main__':
    main()
