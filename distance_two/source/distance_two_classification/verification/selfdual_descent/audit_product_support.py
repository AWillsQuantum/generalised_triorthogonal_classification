"""Independent support groups, candidate extraction and selected-stratum coverage."""
import json
import subprocess
import time
from math import prod

from audit_actual import D2,ENV,HERE,physical,read,sha
from audit import isotropic,rank


def main():
    start=time.monotonic();reports=[];worker=HERE/'full-flag-keys-support'
    for n,domain_path,selection_path in [(28,D2/'baseline/tasks27-28.json',D2/'baseline/logical-survivors27-28.json'),
                                       (30,D2/'data/tasks30.json',D2/'analysis/logical-survivors30.json')]:
        folder=D2/f'results/saturated-n{n}';summary=read(folder/'summary.json');domain=read(domain_path);selection=read(selection_path)
        assert sha(domain_path)==selection['manifest_sha256']==summary['inputs']['domain_sha256']
        assert sha(selection_path)==summary['inputs']['selection_sha256']
        selected={i:domain['tasks'][i] for i in selection['task_indices'] if domain['tasks'][i]['n']==n and domain['tasks'][i]['r']>=2 and domain['tasks'][i]['k']+domain['tasks'][i]['r']==n//2}
        del domain
        assert set(selected)==set(map(int,summary['proof_sha256']))
        payload=''.join(' '.join(map(str,[n,t['r'],0,*t['check_rows']]))+'\n' for t in selected.values())
        proc=subprocess.run([str(worker)],input=payload,text=True,capture_output=True,check=True,env=ENV)
        groups=[json.loads(line) for line in proc.stdout.splitlines()];assert len(groups)==len(selected)
        total_candidates=zero=orbits=0
        for (index,task),group in zip(selected.items(),groups,strict=True):
            path=folder/'proofs'/f'level-{index:06}.json';proof=read(path);assert sha(path)==summary['proof_sha256'][str(index)]
            assert proof['inputs']['task']==task
            census=proof['census'];h=task['check_rows'];k=task['k'];expected=[];projective=weighted_projective=0
            for row in proof['orbits']:
                assert row['automorphism_order']*row['orbit_size']==group['automorphism_group_order']
                valid,intrinsic,coefficient=physical(n,h,row['logical_rows'])
                if valid:
                    projective+=1;weighted_projective+=row['orbit_size']
                    if intrinsic:expected.append(dict(kind='raw_candidate',n=n,r=task['r'],k=k,check_rows=h,
                        logical_rows=row['logical_rows'],intrinsic_k=intrinsic,d_Z=2,error_coefficient=coefficient,orbit_size=row['orbit_size']))
            assert expected==proof['raw_candidates']
            assert census['projective_representatives']==projective and census['weighted_projective']==weighted_projective
            assert census['nonzero_representatives']==len(expected) and census['weighted_nonzero']==sum(x['orbit_size'] for x in expected)
            assert census['representatives']==len(proof['orbits'])
            equations=[a&b for a in h for b in h]
            assert census['quotient_dimension']==n-rank(equations)-len(h)
            if not expected:
                result=read(folder/f'task-{index:06}-orbits.json')
                assert result['block_census_proof_sha256']==sha(path) and result['candidates']==[] and result['census']==census
                zero+=1
            total_candidates+=len(expected);orbits+=len(proof['orbits'])
        assert summary['completed_raw']==len(selected) and summary['zero_candidate_tasks']==zero and summary['candidates']==total_candidates
        reports.append(dict(n=n,complete_selected_maximum_strata=len(selected),full_orbits=orbits,
                            candidates=total_candidates,zero_candidate_task_receipts=zero,
                            summary_sha256=sha(folder/'summary.json')))
    result=dict(status='PASS',source_sha256=sha(HERE/'audit_product_support.py'),support_worker_sha256=sha(worker),
                reports=reports,elapsed_seconds=time.monotonic()-start)
    path=HERE/'product-support-audit.json';assert not path.exists();path.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
