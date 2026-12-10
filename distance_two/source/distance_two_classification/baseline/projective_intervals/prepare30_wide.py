"""Publish all remaining retained n30 nonunit ranks from pinned SQL domains."""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));from prepare30 import INDEX_PIN,PROOF_PIN,encoded
sys.path.insert(0,str(HERE.parent/'indexed_domain'));from domain import Domain,sha
from proofs import Proofs

def main():
    dest=HERE/'domain30-wide';assert not dest.exists();dest.mkdir()
    with Domain(HERE.parent/'indexed_domain/validation30',expected_index_manifest_sha256=INDEX_PIN) as domain:
        proofs=Proofs(HERE.parent/'indexed_domain/proofs30',domain,expected_manifest_sha256=PROOF_PIN)
        groups=[];indices=[]
        for ordinal,start,stop,mask,quotient in proofs.connection.execute('SELECT ordinal,task_start,task_stop,retained_mask,quotient_dimension FROM proofs WHERE retained_mask!=0 ORDER BY ordinal'):
            _,begin,end,h=next(domain.checks(first=ordinal,stop=ordinal+1));assert(start,stop)==(begin,end)
            if h['r']<5:continue
            tasks=[domain.lookup(start+k) for k in range(stop-start) if mask>>k&1]
            assert all(t['n']==30 and t['supported'] and not proofs.reason(t['index']) for t in tasks)
            groups.append(dict(check_space_id=h['id'],check_ordinal=ordinal,quotient_dimension=quotient,tasks=tasks))
            indices.extend(t['index'] for t in tasks)
        assert len(groups)==641 and len(indices)==3853
        old=json.loads((HERE/'domain30/publication.json').read_bytes())
        previous=[t['index'] for name in old['lanes'] for g in json.loads((HERE/'domain30'/f'{name}.json').read_bytes())['groups'] for t in g['tasks']]
        assert len(set(indices+previous))==7409 and len(previous)==3556
        lane=dict(schema='d2-projective-interval-lane-v1',length=30,domain_sha256=domain.domain_sha256,index_manifest_sha256=INDEX_PIN,proof_manifest_sha256=PROOF_PIN,groups=groups)
        path=dest/'laptop.json';path.write_bytes(encoded(lane))
        report=dict(schema='d2-projective-interval-plan-v1',passed=True,length=30,index_manifest_sha256=INDEX_PIN,proof_manifest_sha256=PROOF_PIN,domain_sha256=domain.domain_sha256,selected_tasks=len(indices),selected_groups=len(groups),groups_by_rank=dict(Counter(g['tasks'][0]['r'] for g in groups)),tasks_by_rank=dict(Counter(t['r'] for g in groups for t in g['tasks'])),lane_sha256=sha(path),previous_publication_sha256=sha(HERE/'domain30/publication.json'),all_nonunit_retained_tasks=7409,producer_sha256=sha(Path(__file__)),scope='All retained n30 ranks>=5, disjoint from the existing rank2-4 campaign; their union is all 7409 nonunit retained tasks. Unit-H tasks remain separately assigned.')
        (dest/'publication.json').write_text(json.dumps(report,indent=2)+'\n');proofs.close();print(json.dumps(report))
if __name__=='__main__':main()
