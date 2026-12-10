"""Check complete logical-task coverage and merge Pareto frontiers at exact distance two."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
TASK_ROOT=HERE.parent
sys.path.insert(0,str(HERE))
from run import check_matrix, exact_distance_and_coefficient, solve_width


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_interval_domain(domain):
    """Verify that an interval manifest includes every source check and logical k."""
    if 'minimum_length' not in domain:
        return
    lower,upper=domain['minimum_length'],domain['maximum_length']
    if len(domain['sources'])!=1:
        raise ValueError('Interval domain must identify one complete check-domain source')
    source_name,source_hash=next(iter(domain['sources'].items()))
    source_path=Path(source_name)
    if digest(source_path)!=source_hash:
        raise ValueError('Complete check-domain source digest changed')
    source=json.loads(source_path.read_text())
    if source['schema']!='d2-complete-check-domain-v1' or not source['minimum_length']<=lower<=upper<=source['maximum_length']:
        raise ValueError('Interval is outside the complete check-space domain')
    expected_checks=[c for c in source['check_spaces'] if lower<=c['n']<=upper]
    if domain['check_spaces']!=expected_checks:
        raise ValueError('Interval manifest omitted or changed a check space')
    expected=[]
    for c in expected_checks:
        for k in range(1,c['n']//2-c['r']+1):
            expected.append(dict(index=len(expected),check_space_id=c['id'],n=c['n'],r=c['r'],k=k,
                                 check_rows=c['check_rows'],supported=k<=domain['supported_logical_dimension']))
    if domain['tasks']!=expected:
        raise ValueError('Interval manifest omitted or changed a logical dimension')


def validate_baseline(path, certification_path):
    baseline=json.loads(path.read_text())
    record=dict(path=str(path),sha256=digest(path))
    if baseline['schema']=='d2-small-frontier-v1':
        record['maximum_length']=baseline['maximum_length']
    elif baseline['schema']=='d2-task-frontier-v1':
        if not baseline['complete'] or certification_path is None:
            raise ValueError('A prior task frontier requires complete tasks and --baseline-certification')
        if any(not row['complete'] or row['missing_tasks'] or row['complete_tasks']!=row['expected_tasks']
               for row in baseline['coverage'].values()):
            raise ValueError('Prior frontier contains an incomplete task level')
    else:
        raise ValueError('Unrecognised baseline frontier schema')
    if certification_path is not None:
        certificate=json.loads(certification_path.read_text())
        if certificate['exact_distance']!=2 or certificate['protocols']!=len(baseline['protocols']):
            raise ValueError('Prior cutoff certificate disagrees with baseline scope')
        baseline_bound=False
        for name,expected_hash in certificate['evidence'].items():
            evidence=TASK_ROOT/name
            if digest(evidence)!=expected_hash:
                raise ValueError(f'Prior cutoff evidence changed: {evidence}')
            baseline_bound |= evidence.resolve()==path.resolve() and expected_hash==record['sha256']
        if not baseline_bound:
            raise ValueError('Prior cutoff certificate does not bind this baseline frontier')
        cutoff=certificate['maximum_input_length']
        if 'maximum_length' in record and record['maximum_length']!=cutoff:
            raise ValueError('Baseline cutoff disagrees with certificate')
        if any(row['n']>cutoff for row in baseline['protocols']):
            raise ValueError('Baseline contains protocols beyond its certified cutoff')
        record.update(maximum_length=cutoff,certification=dict(path=str(certification_path),sha256=digest(certification_path)))
    return baseline,record


def verify_exclusions(certificate_path,domain_path,verification_path,results):
    """Run the separate GF(2) proof checker; never manufacture an orbit census."""
    certificate=json.loads(certificate_path.read_text())
    if certificate['schema']!='d2-logical-exclusion-certificates-v1' or certificate['manifest']['sha256']!=digest(domain_path):
        raise ValueError('Exclusion certificates belong to a different task domain')
    verifier=TASK_ROOT/'analysis/verify_logical_pruning.py'
    subprocess.run([sys.executable,'-I','-B',str(verifier),str(certificate_path),
                    '--output',str(verification_path)],check=True,capture_output=True,text=True)
    verification=json.loads(verification_path.read_text())
    if (not verification['passed'] or verification['certificate_sha256']!=digest(certificate_path)
            or verification['manifest_sha256']!=digest(domain_path) or verification['verifier_sha256']!=digest(verifier)):
        raise ValueError('Independent exclusion verification has inconsistent provenance')
    excluded={record['task_index']:record for record in certificate['excluded_tasks']}
    for index,proof in excluded.items():
        if index not in results:
            continue
        result=results[index]
        census=result['census']
        if result['candidates'] or census['nonzero_representatives'] or census['weighted_nonzero']:
            raise ValueError(f'Task {index} produced nonzero candidates despite a verified exclusion')
        if proof['claim']=='no_isotropic_subspace' and census['weighted_subspaces']:
            raise ValueError(f'Task {index} contradicts its empty-isotropic-domain proof')
        if proof['claim']=='no_projective_protocol' and census['weighted_projective']:
            raise ValueError(f'Task {index} contradicts its no-projective-protocol proof')
    record=dict(path=str(certificate_path),sha256=digest(certificate_path),
                verification=dict(path=str(verification_path),sha256=digest(verification_path),
                                  verifier_path=str(verifier),verifier_sha256=digest(verifier)),
                proved_excluded_tasks=len(excluded))
    return excluded,record


def read_tasks(domain_path, folders):
    domain=json.loads(domain_path.read_text())
    validate_interval_domain(domain)
    domain_hash=digest(domain_path)
    tasks={task['index']:task for task in domain['tasks']}
    results={}
    receipts={}
    for folder in folders:
        for path in sorted(folder.rglob('task-*-orbits.json')):
            result=json.loads(path.read_text())
            inputs=result['inputs']
            if inputs['domain_sha256']!=domain_hash:
                raise ValueError(f'{path} belongs to a different domain')
            index=inputs['task']['index']
            if inputs['task']!=tasks[index]:
                raise ValueError(f'{path} has a mismatched task specification')
            census=result['census']
            if census['kind']!='census' or census['mode']!='orbits' or any(census[k]!=tasks[index][k] for k in ('n','r','k')):
                raise ValueError(f'{path} has a mismatched census')
            candidates=result['candidates']
            if len(candidates)!=census['nonzero_representatives']:
                raise ValueError(f'{path} omitted a candidate')
            if sum(x['orbit_size'] for x in candidates)!=census['weighted_nonzero']:
                raise ValueError(f'{path} weighted candidate counts disagree')
            scientific=dict(census=census,candidates=candidates)
            if index in results and results[index]!=scientific:
                raise ValueError(f'Independent replicas differ for task {index}')
            results[index]=scientific
            receipts.setdefault(index,[]).append(dict(path=str(path),sha256=digest(path),worker_sha256=inputs['worker_sha256']))
    return domain,results,receipts


def add_frontier(frontiers,row):
    if row['d_Z']!=2:
        raise ValueError('Non-distance-two protocol')
    costs=('n','N','w')
    key=row['output_id']
    frontier=frontiers.setdefault(key,[])
    if any(all(old[c]<=row[c] for c in costs) for old in frontier):
        return
    frontier[:]=[old for old in frontier if not all(row[c]<=old[c] for c in costs)]
    frontier.append(row)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path)
    p.add_argument('folders',nargs='+',type=Path)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--baseline-certification',type=Path)
    p.add_argument('--exclusion-certificates',type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--verify-widths',action='store_true')
    args=p.parse_args()
    domain,results,receipts=read_tasks(args.domain,args.folders)
    excluded={}
    exclusion_record=None
    if args.exclusion_certificates:
        excluded,exclusion_record=verify_exclusions(args.exclusion_certificates,args.domain,
            args.output.with_suffix('.exclusions-verified.json'),results)
    by_length={n:[] for n in range(domain.get('minimum_length',0),domain.get('maximum_length',-1)+1)}
    for task in domain['tasks']:
        by_length.setdefault(task['n'],[]).append(task['index'])
    coverage={str(n):dict(expected_tasks=len(ids),
                          complete_tasks=sum(i in results or i in excluded for i in ids),
                          counted_tasks=sum(i in results for i in ids),
                          proved_excluded_tasks=sum(i in excluded for i in ids),
                          counted_and_excluded_tasks=sum(i in results and i in excluded for i in ids),
                          missing_tasks=[i for i in ids if i not in results and i not in excluded],
                          complete=all(i in results or i in excluded for i in ids))
              for n,ids in sorted(by_length.items())}
    frontiers={}
    baseline=None
    baseline_record=None
    if args.baseline:
        baseline,baseline_record=validate_baseline(args.baseline,args.baseline_certification)
        for row in baseline['protocols']:
            add_frontier(frontiers,row)
    elif args.baseline_certification:
        raise ValueError('--baseline-certification requires --baseline')
    for index,result in sorted(results.items()):
        for candidate in result['candidates']:
            row=dict(candidate)
            row['source_task']=index
            add_frontier(frontiers,row)
    frontier=[row for group in frontiers.values() for row in group]
    for row in frontier:
        _,columns=check_matrix(row['generator_matrix_rows'],row['k'])
        distance,coefficient=exact_distance_and_coefficient(columns,row['k'])
        assert distance==2 and coefficient==row['error_coefficient']
        if args.verify_widths:
            width,_=solve_width(row['generator_matrix_rows'],row['k'])
            assert width==row['w']
    frontier.sort(key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    continuous_cutoff=None
    if baseline_record and 'minimum_length' in domain:
        prior_cutoff=baseline_record['maximum_length']
        if domain['minimum_length']!=prior_cutoff+1:
            raise ValueError('Current interval does not immediately follow the prior certified cutoff')
        continuous_cutoff=prior_cutoff
        for n in range(domain['minimum_length'],domain['maximum_length']+1):
            if not coverage[str(n)]['complete']:
                break
            continuous_cutoff=n
    result=dict(schema='d2-task-frontier-v1',domain_sha256=digest(args.domain),
                baseline=baseline_record,continuous_maximum_length=continuous_cutoff,
                complete=all(row['complete'] for row in coverage.values()),coverage=coverage,
                receipt_inventory=receipts,exclusion_certificates=exclusion_record,protocols=frontier)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Task coverage',sum(r['complete_tasks'] for r in coverage.values()),'/',len(domain['tasks']),
          ';',len(frontier),'Pareto triples; complete',result['complete'])


if __name__=='__main__':
    main()
