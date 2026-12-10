"""Bind projective-only raw levels to legacy output IDs and exact width witnesses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from capture import encoded,publish,sha

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'))
from candidate import cached,compute,inputs_for
sys.path.insert(0,str(D2/'verification'))
from audit_cutoff import verify_matrix

def one(item):
    task,raw_root,output,tensor,summary,verify_only=item
    h=task['check_space_id'];idx=task['index'];k=task['k']
    folder=raw_root/h;level=folder/f'q{k:02}.jsonl'
    proof=json.loads((folder/'complete.json').read_bytes())
    assert sha(level)==proof['levels'][level.name]
    rows=[json.loads(line) for line in level.open()];census=rows.pop()
    assert census['kind']=='projective_census' and census['k']==k and census['r']==task['r'] and census['n']==task['n']
    assert len(rows)==census['nonzero_representatives'] and sum(c['orbit_size'] for c in rows)==census['weighted_nonzero']
    binding=dict(inputs=dict(domain_sha256=summary['domain_sha256'],worker_sha256=proof['inputs']['binary_sha256']),stdout_sha256=proof['levels'][level.name])
    candidates=[];evidence=[]
    for i,raw in enumerate(rows):
        assert raw['kind']=='raw_candidate' and all(task[f]==raw[f] for f in ('n','k','r','check_rows'))
        result=dict(raw,kind='candidate');record={}
        for op in ('canonical','width'):
            path=output/'candidate-cache'/h/f'q{k:02}'/f'candidate-{i:08}-{op}.json'
            binary=tensor if op=='canonical' else None
            if not verify_only:
                compute(raw,binding,op,path,binary)
            cache=cached(path,inputs_for(raw,binding,op,binary))
            assert cache is not None
            result.update(cache['result'])
            record[op]=[str(path.relative_to(output)),sha(path)]
        q=result['intrinsic_k']
        result['output_id']=('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in result['output_words'])
        verify_matrix(result)
        candidates.append(result);evidence.append(record)
    dest=output/f'projective-task-{idx:06}.json'
    document=dict(schema='d2-projective-nonunit-task-v1',task=task,domain_sha256=summary['domain_sha256'],
                  raw_level_sha256=sha(level),capture_proof_sha256=sha(folder/'complete.json'),
                  projective_census=census,candidates=candidates,cache_bindings=evidence)
    if verify_only:
        assert dest.read_bytes()==encoded(document)
    else:
        publish(dest,encoded(document))
    return idx,sha(dest),len(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('domain','lane','raw','output','raw_binary','tensor'):p.add_argument(n,type=Path)
    p.add_argument('--workers',type=int,default=3);p.add_argument('--verify-only',action='store_true')
    p.add_argument('--check-ranks',type=int,nargs='+',default=[2,3,4]);a=p.parse_args()
    assert __debug__ and a.workers>0
    for n in ('domain','lane','raw','output','raw_binary','tensor'):setattr(a,n,getattr(a,n).resolve())
    domain=json.loads(a.domain.read_bytes());lane=json.loads(a.lane.read_bytes())
    assert sha(a.domain)==lane['domain_sha256']
    for f in (a.raw_binary,a.tensor):
        assert sha(f)==json.loads(f.with_suffix('.build.json').read_bytes())['binary_sha256']
    a.output.mkdir(exist_ok=True,parents=True)
    assert set(a.check_ranks)<={2,3,4}
    summary=dict(domain_sha256=sha(a.domain),lane_sha256=sha(a.lane),raw_root=str(a.raw.relative_to(D2)),check_ranks=sorted(set(a.check_ranks)),
                 source_sha256=sha(Path(__file__)),raw_binary_sha256=sha(a.raw_binary),tensor_sha256=sha(a.tensor))
    tasks=[];capture_source=sha(a.lane.parent/'capture.py')
    for g in lane['groups']:
        if g['tasks'][0]['r'] not in a.check_ranks:continue
        proof=json.loads((a.raw/g['check_space_id']/'complete.json').read_bytes());inputs=proof['inputs']
        assert proof['schema']=='d2-coincident-column-projective-levels-v1'
        assert inputs['lane_sha256']==summary['lane_sha256'] and inputs['domain_sha256']==summary['domain_sha256']
        assert inputs['binary_sha256']==summary['raw_binary_sha256'] and inputs['build_sha256']==sha(a.raw_binary.with_suffix('.build.json'))
        assert inputs['driver_sha256']==capture_source and inputs['required_tasks']==g['tasks']
        assert inputs['target_k']==max(t['k'] for t in g['tasks'])
        assert set(proof['levels'])=={f'q{k:02}.jsonl' for k in range(1,inputs['target_k']+1)}
        for t in g['tasks']:
            assert t==domain['tasks'][t['index']] and t['check_space_id']==inputs['check_space_id']==g['check_space_id']
            assert t['n']==28 and t['check_rows']==inputs['check_rows'] and 2<=t['r']<=4
            tasks.append(t)
    assert len({t['index'] for t in tasks})==len(tasks)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        evidence=list(pool.map(one,[(t,a.raw,a.output,a.tensor,summary,a.verify_only) for t in tasks]))
    publication=dict(summary,schema='d2-resolved-projective-nonunit-batch-v1',tasks=len(evidence),
                     candidates=sum(row[2] for row in evidence),receipts={str(i):h for i,h,_ in evidence})
    target=a.output/'publication.json'
    if a.verify_only:assert target.read_bytes()==encoded(publication)
    else:publish(target,encoded(publication))
    print(publication['tasks'],publication['candidates'],flush=True)

if __name__=='__main__':main()
