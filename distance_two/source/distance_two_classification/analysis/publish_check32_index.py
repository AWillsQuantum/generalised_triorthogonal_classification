"""Publish only the independently completed n32 H domain and cap14 indexed task domain."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'baseline/indexed_domain'))
from domain import Domain,create,sha
from append_complete import append,metadata


def main():
    base=ROOT/'data/check-spaces-through31.json';sweep=ROOT/'results/engaging/check-domain-n32/domain.json'
    audit_path=ROOT/'analysis/check-domain-n32-audit.json';audit=json.loads(audit_path.read_text())
    assert audit['passed'] is True and audit['length']==32 and audit['eligible_classes']==1597744
    prior=metadata(base);previous=next(record for record in prior['census'] if record['n']==31)
    assert audit['previous_sweep_domain_sha256']==previous['receipt_sha256']
    publication=ROOT/'analysis/check-domain-n32-publication.json'
    if publication.exists():raise ValueError('Publication already complete; verify its hashes instead of replacing it')
    source=ROOT/'data/check-spaces-through32.json'
    if not source.exists():append(base,sweep,audit_path,source)
    else:
        actual=metadata(source)
        assert actual['base_domain']['sha256']==sha(base)
        assert actual['census'][-1]['independent_audit_sha256']==sha(audit_path)
        assert actual['census'][-1]['receipt_sha256']==sha(sweep)
    index=ROOT/'data/tasks32-indexed'
    relative_source=str(source.relative_to(ROOT.parent))
    if not index.exists():create(source,index,32,32,14,source_name=relative_source)
    with Domain(index) as domain:
        verification=domain.verify()
        assert domain.metadata['task_count']==14695016 and domain.metadata['check_count']==1597744
        assert domain.metadata['unsupported_task_count']==1
        unsupported=list(domain.connection.execute('SELECT task_start+14,body FROM checks WHERE task_stop-task_start>14'))
        assert len(unsupported)==1
        index_number,body=unsupported[0];task=domain.lookup(index_number)
        assert task['r']==1 and task['k']==15 and task['check_rows']==[(1<<32)-1] and task['supported'] is False
        result=dict(schema='d2-check-domain-and-index-publication-v1',passed=True,length=32,
            complete_check_domain=dict(path=str(source.relative_to(ROOT)),sha256=sha(source)),
            audit=dict(path=str(audit_path.relative_to(ROOT)),sha256=sha(audit_path)),
            previous_sweep_matches_immutable_base=True,previous_sweep_sha256=previous['receipt_sha256'],
            indexed_tasks=dict(path=str(index.relative_to(ROOT)),manifest_sha256=sha(index/'index.json'),
                database_sha256=sha(index/'domain.sqlite'),verification=verification),
            unsupported_tasks=[task],scope='Complete check/task domain only; logical classification at length32 is not complete.',
            publisher_sha256=sha(Path(__file__)))
        publication.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
