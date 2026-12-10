"""Independent reconstruction, physical schedules and Pareto audit of n31."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
REPO=D2.parent
spec=importlib.util.spec_from_file_location('independent_matrix_audit', D2/'verification/audit_through25.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def object_sha(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def main():
    started=time.monotonic()
    campaign=D2/'results/engaging/31-length31-b98aab1811292c27'
    domain_path=D2/'data/tasks31.json'; domain=read(domain_path); dh=sha(domain_path)
    selection=read(D2/'analysis/logical-survivors31.json')
    frontier_path=D2/'results/frontier-interval31.json';frontier=read(frontier_path)
    assert frontier['complete'] and frontier['continuous_maximum_length'] is None
    assert frontier['domain_sha256']==dh and frontier['coverage']['31']['missing_tasks']==[]
    builds=D2/'baseline/length30_31/build-engaging'
    raw_hash=sha(builds/'raw-worker-length31');tensor_hash=sha(builds/'tensor-worker-length31')
    for name in ('raw-worker-length31','tensor-worker-length31'):
        assert read(builds/(name+'.build.json'))['binary_sha256']==sha(builds/name)
    sources={name:sha(D2/'baseline/staged_production'/name) for name in ('pipeline.py','candidate.py','raw_stage.py','process_control.py')}
    cache_sources={key:value for key,value in sources.items() if key!='pipeline.py'}
    width_sources=cache_sources|{'baseline/run.py':sha(D2/'baseline/run.py'),
        'research/verification/width.py':sha(REPO/'research/verification/width.py'),
        'code/code/protocol_checks.py':sha(REPO/'code/code/protocol_checks.py')}
    all_rows=[];inventory=[];degenerate=0;cache_count=0
    for index in selection['task_indices']:
        task=domain['tasks'][index];path=campaign/f'task-{index:06d}-orbits.json';result=read(path)
        assert result['schema']=='d2-logical-task-result-v1'
        inputs=result['inputs'];assert inputs['task']==task and inputs['domain_sha256']==dh
        assert inputs['worker_sha256']==raw_hash and inputs['source_sha256']==sources
        assert inputs['execution']['tensor_worker_sha256']==tensor_hash
        evidence=result['staged_evidence'];receipt_path=campaign/evidence['raw_level_receipt']
        assert sha(receipt_path)==evidence['raw_level_receipt_sha256']
        receipt=read(receipt_path);raw_path=receipt_path.with_name(receipt_path.name.replace('.receipt.json','.jsonl'))
        assert sha(raw_path)==receipt['stdout_sha256']==inputs['execution']['raw_level_stdout_sha256']
        records=[json.loads(line) for line in raw_path.read_text().splitlines()]
        assert records.pop()==result['census']==receipt['census']
        assert len(records)==len(result['candidates'])==len(evidence['candidate_caches'])
        for j,(raw,row,entry) in enumerate(zip(records,result['candidates'],evidence['candidate_caches'],strict=True)):
            assert entry['candidate_index']==j
            matrix={key:raw[key] for key in ('n','k','r','logical_rows','check_rows')}
            expected=dict(raw,kind='candidate')
            for operation in ('width','canonical'):
                cache_path=campaign/entry[operation+'_path'];assert sha(cache_path)==entry[operation+'_sha256']
                cache=read(cache_path);assert cache['schema']==f'd2-staged-{operation}-result-v1'
                identity=dict(schema='d2-staged-candidate-input-v1',operation=operation,
                    raw_record_sha256=object_sha(raw),full_matrix_sha256=object_sha(matrix),
                    raw_level_stdout_sha256=receipt['stdout_sha256'],raw_worker_sha256=raw_hash,
                    domain_sha256=dh,source_sha256=width_sources if operation=='width' else cache_sources)
                if operation=='canonical':identity['tensor_worker_sha256']=tensor_hash
                assert cache['inputs']==identity and object_sha(cache['result'])==cache['result_sha256']
                expected.update(cache['result']);cache_count+=1
            expected['output_id']=('Q' if expected['canonicalization']=='lexicographic' else 'GQ')+str(expected['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in expected['output_words'])
            assert row==expected
            assert row['generator_matrix_rows']==[''.join(str((value>>j)&1) for j in range(31)) for value in raw['logical_rows']+raw['check_rows']]
            degenerate+=audit.verify_matrix(row)>0
            all_rows.append(row)
        assert sum(x['orbit_size'] for x in records)==result['census']['weighted_nonzero']
        inventory.append(dict(path=str(path.relative_to(D2)),sha256=sha(path)))
    assert audit.pareto(all_rows)=={audit.semantic(row) for row in frontier['protocols']}
    widths=read(HERE/'interval31-width-forward.json')
    assert widths['frontier_sha256']==sha(frontier_path) and widths['protocols_verified']==len(frontier['protocols'])
    output=dict(schema='d2-independent-length31-interval-audit-v1',status='PASS',
        scope='Length exactly 31; this is not a continuous cutoff certification',
        expected_tasks=len(domain['tasks']),actual_retained_task_receipts=len(inventory),
        proof_excluded_tasks=frontier['coverage']['31']['proved_excluded_tasks'],
        physical_candidates=len(all_rows),degenerate_output_candidates_retained=degenerate,
        candidate_caches_reconstructed=cache_count,pareto_triples=len(frontier['protocols']),
        output_classes=len({x['output_id'] for x in frontier['protocols']}),
        maximum_intrinsic_dimension=max(x['intrinsic_k'] for x in all_rows),
        frontier_sha256=sha(frontier_path),domain_sha256=dh,
        evidence={str(p.relative_to(D2)):sha(p) for p in [HERE/'raw31-complete-fetch.json',HERE/'interval31-width-forward.json',
            D2/'results/frontier-interval31.exclusions-verified.json',D2/'analysis/logical-pruning31.json',
            builds/'raw-worker-length31.build.json',builds/'tensor-worker-length31.build.json',
            HERE/'certification.json',D2/'verification/audit_through25.py',Path(__file__)]},
        receipt_inventory=inventory,elapsed_seconds=time.monotonic()-started,
        limitation='Canonical tensor algorithms are the hash-bound previously audited implementation; all physical rows, literal schedules, stage identities and Pareto costs are independently replayed here. All 464 frontier widths were independently optimized by forward search.')
    target=HERE/'interval31-audit.json'
    if target.exists():raise ValueError('Do not overwrite completed audit')
    target.write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps({k:v for k,v in output.items() if k not in ('evidence','receipt_inventory')}))


if __name__=='__main__':main()
