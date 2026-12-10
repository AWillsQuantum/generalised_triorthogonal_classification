"""Independent arithmetic cross-check after the complete four-sector audit.

Count new graph classes directly from the final fallback stream against the
preserved prior graph IDs. Do not infer that increment from the final totals.
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def main():
    output = HERE/'final-count-crosscheck.json'
    assert not output.exists()
    final_path = D2/'results/frontier-through30/certification.json'
    final = read(final_path)
    assert final['schema'] == 'd2-through30-four-sector-certification-v1'
    assert final['status'] == 'PASS' and final['complete_within_scope'] is True
    assert (final['maximum_input_length'], final['exact_distance']) == (30, 2)
    audit_path = D2/final['independent_audit']['path']
    assert sha(audit_path) == final['independent_audit']['sha256']
    audit = read(audit_path)
    assert audit['status'] == 'PASS' and audit['complete_within_scope'] is True
    assert audit['publication_sha256'] == final['publication_sha256']
    assert (audit['output_classes'], audit['pareto_triples']) == (final['output_classes'], final['pareto_triples'])
    entry = final['source_sector_certificates']['alternating11']
    sector_path = D2/entry['path']
    assert sha(sector_path) == entry['sha256']
    sector = read(sector_path)
    assert sector['status'] == 'PASS' and sector['complete_within_stated_sector'] is True
    assert sector['prior_classes_retained'] == 44707
    assert sector['new_bounded_classes'] == 52676756
    overlap_path = D2/'verification/unit_native_output/prior-overlap-full-audit.json'
    assert sha(overlap_path) == 'f1cd0bc1f585fe05212f13a4f72fb8c36caab49ed2e320c436c8edfbe21ba0b6'
    overlap = read(overlap_path)
    assert overlap['status'] == 'PASS'
    assert overlap['groups_sha256'] == sector['inputs']['groups']['sha256']
    assert (overlap['prior_bounded_reobserved'], overlap['prior_bounded_absent']) == (44526, 138)
    assert overlap['new_bounded_classes'] == sector['new_bounded_classes']
    fallback_path = Path(sector['inputs']['fallback']['path']).resolve()
    assert fallback_path.is_relative_to(D2) and sha(fallback_path) == sector['inputs']['fallback']['sha256']
    fallback = read(fallback_path)
    assert fallback['schema'] == 'd2-unit11-exact-fallback-resolution-v1'
    assert fallback['status'] == 'PASS' and fallback['complete_for_unsupported_domain'] is True
    assert fallback['unsupported_physical'] == 3979 and not fallback['tail_control']
    prior_path = D2/'results/unit-mid-q11-v1/identity.json'
    assert sha(prior_path) == '14af9562fc476da6ec7d3d555d80a807b4bb9216a02fdf1451465f87e227f08d'
    prior = {tuple(v['output_words']) for tag, v in read(prior_path)['classes'].items()
             if tag.startswith('fallback-')}
    assert len(prior) == 43
    stream = fallback_path.parent/fallback['records']['file']
    assert sha(stream) == fallback['records']['sha256']
    actual = set()
    occurrences = 0
    with stream.open() as f:
        for line in f:
            row = json.loads(line)
            key = tuple(row['output_words'])
            assert key not in actual
            actual.add(key)
            assert row['output_id'] == 'GQ11_'+''.join(f'{x:016x}' for x in key)
            assert (row['intrinsic_k'], row['d_Z'], row['n'], row['N'], row['w']) == (11, 2, 30, 12, 12)
            occurrences += row['physical_occurrences']
    assert len(actual) == fallback['records']['classes'] and occurrences == 3979
    new = len(actual-prior)
    assert fallback['new_classes'] == sector['new_original_graph_classes'] == new
    assert sector['output_classes'] == sector['pareto_triples'] == 52721463+new
    assert final['pareto_triples'] == 59345550+new
    assert final['output_classes'] == 59345408+new
    assert final['pareto_triples']-final['output_classes'] == 142
    assert final['exact_prior_rows_retained'] == 156633
    evidence = [final_path, audit_path, sector_path, overlap_path, fallback_path, stream, prior_path, Path(__file__)]
    result = dict(schema='d2-final-through30-count-crosscheck-v1', status='PASS',
                  new_q11_graph_classes=new, q11_output_classes=sector['output_classes'],
                  cumulative_output_classes=final['output_classes'],
                  cumulative_pareto_triples=final['pareto_triples'],
                  prior_rows_preserved=156633, extra_tradeoff_rows=142,
                  files={str(p.relative_to(D2)): sha(p) for p in evidence},
                  scope='Independent count consistency following the complete streamed union audit. The fallback increment is counted directly against original prior IDs.')
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
