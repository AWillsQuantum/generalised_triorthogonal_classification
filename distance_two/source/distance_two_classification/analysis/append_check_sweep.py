"""Append a verified complete single-length sweep to an immutable prior domain."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


p = argparse.ArgumentParser(description=__doc__)
for name in ['base', 'sweep', 'audit', 'output']:
    p.add_argument('--'+name, type=Path, required=True)
a = p.parse_args()
assert a.output.resolve() != a.base.resolve()
base = json.loads(a.base.read_text())
domain = json.loads(a.sweep.read_text())
audit = json.loads(a.audit.read_text())
assert base['schema'] == 'd2-complete-check-domain-v1'
assert audit['schema'] == 'd2-check-sweep-audit-v1' and audit['passed'] is True
assert audit['domain_sha256'] == digest(a.sweep)
n = domain['maximum_length']
assert n == domain['minimum_length'] == audit['length'] == base['maximum_length']+1
assert domain['complete'] is True
root = Path(__file__).resolve().parents[1]
result = dict(base)
result['maximum_length'] = n
result['native_sha256'] = domain['native_sha256']
result['native_sha256_by_length'] = dict(base['native_sha256_by_length'], **{str(n): domain['native_sha256']})
result['base_domain'] = dict(path=str(a.base.resolve().relative_to(root)), sha256=digest(a.base))
result['census'] = base['census']+[dict(n=n, griesmer_rank_ceiling=domain['rank_ceiling'],
    exhaustive_census=domain['census'],
    excluded_distinct_syndrome_classes=audit['full_support_classes']-audit['eligible_classes'],
    retained_by_rank=audit['retained_by_rank'],
    receipt=str(a.sweep.resolve().relative_to(root)), receipt_sha256=digest(a.sweep),
    independent_audit=str(a.audit.resolve().relative_to(root)), independent_audit_sha256=digest(a.audit))]
result['check_spaces'] = base['check_spaces']+domain['check_spaces']
assert result['check_spaces'][:len(base['check_spaces'])] == base['check_spaces']
assert len({c['id'] for c in result['check_spaces']}) == len(result['check_spaces'])
a.output.write_text(json.dumps(result, indent=2)+'\n')
assert digest(a.base) == result['base_domain']['sha256']
print(len(result['check_spaces']), 'eligible check spaces through', n, 'output_sha256', digest(a.output))
