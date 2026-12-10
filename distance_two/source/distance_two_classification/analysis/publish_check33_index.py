"""Publish only the independently completed n33 H domain and cap14 indexed task domain."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'baseline/indexed_domain'))
from domain import Domain,create,sha
from append_complete import append,metadata


def main():
    base=ROOT/'data/check-spaces-through32.json';sweep=ROOT/'results/engaging/check-domain-n33/domain.json'
    audit_path=ROOT/'analysis/check-domain-n33-audit.json';audit=json.loads(audit_path.read_text())
    assert audit['passed'] is True and audit['length']==33 and audit['eligible_classes']==13207
    prior=metadata(base);previous=next(record for record in prior['census'] if record['n']==32)
    assert audit['previous_sweep_domain_sha256']==previous['receipt_sha256']
    publication=ROOT/'analysis/check-domain-n33-publication.json'
    if publication.exists():raise ValueError('Publication already complete; verify its hashes instead of replacing it')
    source=ROOT/'data/check-spaces-through33.json'
    if not source.exists():append(base,sweep,audit_path,source)
    else:
        actual=metadata(source)
        assert actual['base_domain']['sha256']==sha(base)
        assert actual['census'][-1]['independent_audit_sha256']==sha(audit_path)
        assert actual['census'][-1]['receipt_sha256']==sha(sweep)
    index=ROOT/'data/tasks33-indexed'
    relative_source=str(source.relative_to(ROOT.parent))
    if not index.exists():create(source,index,33,33,14,source_name=relative_source)
    with Domain(index) as domain:
        verification=domain.verify()
        assert domain.metadata['task_count']==131099 and domain.metadata['check_count']==13207
        assert domain.metadata['unsupported_task_count']==0
        result=dict(schema='d2-check-domain-and-index-publication-v1',passed=True,length=33,
            complete_check_domain=dict(path=str(source.relative_to(ROOT)),sha256=sha(source)),
            audit=dict(path=str(audit_path.relative_to(ROOT)),sha256=sha(audit_path)),
            previous_sweep_matches_immutable_base=True,previous_sweep_sha256=previous['receipt_sha256'],
            indexed_tasks=dict(path=str(index.relative_to(ROOT)),manifest_sha256=sha(index/'index.json'),
                database_sha256=sha(index/'domain.sqlite'),verification=verification),
            unsupported_tasks=[],scope='Complete check/task domain only; logical classification at length33 is not complete.',
            publisher_sha256=sha(Path(__file__)))
        publication.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
