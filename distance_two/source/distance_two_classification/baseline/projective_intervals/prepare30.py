"""Bind the complete retained n30 rank2/3/4 tasks to disjoint execution lanes."""
import hashlib,json,sys
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'indexed_domain'))
from domain import Domain,sha
from proofs import Proofs

INDEX_PIN='13fb38d303aec5b49b10207648f59d93f511e3e2798de6e2be9a61a8bc5fe55d'
PROOF_PIN='378295423491709d507925126594d4a70f787db528e24d142cd4f9f3c89ef90f'
def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()

def main():
    destination=HERE/'domain30';assert not destination.exists();destination.mkdir()
    with Domain(HERE.parent/'indexed_domain/validation30',expected_index_manifest_sha256=INDEX_PIN) as domain:
        proofs=Proofs(HERE.parent/'indexed_domain/proofs30',domain,expected_manifest_sha256=PROOF_PIN)
        groups=[];selected=[]
        for ordinal,start,stop,mask,quotient in proofs.connection.execute('SELECT ordinal,task_start,task_stop,retained_mask,quotient_dimension FROM proofs WHERE retained_mask!=0 ORDER BY ordinal'):
            _,begin,end,h=next(domain.checks(first=ordinal,stop=ordinal+1))
            assert (start,stop)==(begin,end)
            if h['r'] not in (2,3,4):continue
            tasks=[domain.lookup(start+k) for k in range(stop-start) if mask>>k&1]
            assert all(t['n']==30 and t['supported'] and not proofs.reason(t['index']) for t in tasks)
            groups.append(dict(check_space_id=h['id'],check_ordinal=ordinal,quotient_dimension=quotient,tasks=tasks))
            selected.extend(t['index'] for t in tasks)
        assert len(groups)==391 and len(selected)==3556
        laptop=[g for g in groups if g['tasks'][0]['r']==4 and g['quotient_dimension']==16]
        remaining=[g for g in groups if g['tasks'][0]['r']in(3,4) and g not in laptop]
        rank2=[g for g in groups if g['tasks'][0]['r']==2]
        # Descending cost spread across sites; logical H groups are never split.
        remaining.sort(key=lambda g:(-g['quotient_dimension'],-g['tasks'][-1]['k'],g['check_space_id']))
        lanes=dict(laptop=laptop,engaging=remaining[::2],perlmutter=remaining[1::2],
                   engaging_rank2=rank2[::2],perlmutter_rank2=rank2[1::2])
        ordered=[t['index'] for gs in lanes.values() for g in gs for t in g['tasks']]
        assert len(ordered)==len(set(ordered)) and sorted(ordered)==sorted(selected)
        records={}
        for name,values in lanes.items():
            value=dict(schema='d2-projective-interval-lane-v1',length=30,domain_sha256=domain.domain_sha256,
                index_manifest_sha256=INDEX_PIN,proof_manifest_sha256=PROOF_PIN,groups=values)
            path=destination/f'{name}.json';path.write_bytes(encoded(value))
            records[name]=dict(path=str(path),sha256=sha(path),groups=len(values),tasks=sum(len(g['tasks']) for g in values),
                groups_by_rank=dict(Counter(g['tasks'][0]['r'] for g in values)))
        report=dict(schema='d2-projective-interval-plan-v1',passed=True,length=30,index_manifest_sha256=INDEX_PIN,
            proof_manifest_sha256=PROOF_PIN,domain_sha256=domain.domain_sha256,selected_tasks=len(selected),
            selected_groups=len(groups),rank3_4_groups=375,rank3_4_tasks=3403,rank2_groups=16,rank2_tasks=153,
            ordered_domain_indices_sha256=hashlib.sha256(''.join(f'{i}\n' for i in selected).encode()).hexdigest(),
            lanes=records,producer_sha256=sha(Path(__file__)),scope='All existing retained n30 rank3/4 tasks, plus separate rank2 lanes. Rank1 and ranks>=5 remain outside this campaign.')
        (destination/'publication.json').write_text(json.dumps(report,indent=2)+'\n');proofs.close();print(json.dumps(report))

if __name__=='__main__':main()
