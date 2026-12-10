"""Certify equal task orbit sets despite changed physical representative matrices."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import check_matrix, exact_distance_and_coefficient
from width import schedule


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validated(path):
    d=json.loads(path.read_text());task=d['inputs']['task'];census=d['census'];rows=d['candidates']
    if d['schema']!='d2-logical-task-result-v1' or census['kind']!='census' or census['mode']!='orbits':raise ValueError('Wrong complete-task schema')
    if any(census[k]!=task[k] for k in ('n','r','k')):raise ValueError('Census/task mismatch')
    if len(rows)!=census['nonzero_representatives'] or sum(c['orbit_size'] for c in rows)!=census['weighted_nonzero']:raise ValueError('Candidate census mismatch')
    for c in rows:
        if any(c[k]!=task[k] for k in ('n','r','k','check_rows')):raise ValueError('Candidate task mismatch')
        matrix=[format(v,f'0{c["n"]}b')[::-1] for v in c['logical_rows']+c['check_rows']]
        if matrix!=c['generator_matrix_rows'] or len(matrix)!=c['N'] or len(c['logical_rows'])!=c['k']:raise ValueError('Physical rows disagree')
        _,columns=check_matrix(matrix,c['k'])
        distance,coefficient=exact_distance_and_coefficient(columns,c['k'])
        if len(set(columns))!=c['n'] or distance!=c['d_Z'] or distance!=2 or coefficient!=c['error_coefficient']:raise ValueError('Invalid projective distance-two witness')
        if schedule(matrix,c['k'],c['schedule']['order_1based'])!=c['schedule'] or c['schedule']['width']!=c['w']:raise ValueError('Invalid width schedule')
    return d


def orbit_signature(record,worker):
    candidates=record['candidates']
    text=''.join(' '.join(map(str,[c['n'],c['r'],c['k'],*c['check_rows'],*c['logical_rows']]))+'\n' for c in candidates)
    result=subprocess.run([str(worker.resolve())],input=text,text=True,capture_output=True,check=True)
    keys=[json.loads(line) for line in result.stdout.splitlines()]
    if len(keys)!=len(candidates):raise ValueError('Flag checker returned wrong number of keys')
    signature={}
    for c,key in zip(candidates,keys):
        index=tuple(key['key_words'])
        if index in signature:raise ValueError('Repeated marked-code orbit')
        signature[index]=dict(scientific={k:v for k,v in c.items() if k not in {'logical_rows','check_rows','generator_matrix_rows','schedule'}},
                              automorphism_group_order=key['automorphism_group_order'])
    return signature


def compare(left,right,worker):
    a,b=validated(left),validated(right)
    if any(a['inputs'][k]!=b['inputs'][k] for k in ('task','domain_sha256')):raise ValueError('Receipts belong to different tasks or domains')
    if a['census']!=b['census']:raise ValueError('Exact task censuses differ')
    if orbit_signature(a,worker)!=orbit_signature(b,worker):raise ValueError('Marked orbit sets or scientific parameters differ')
    return dict(schema='d2-marked-layer-task-equivalence-v1',passed=True,task=a['inputs']['task'],domain_sha256=a['inputs']['domain_sha256'],
                receipts=[dict(path=str(p.resolve()),sha256=digest(p),worker_sha256=d['inputs']['worker_sha256']) for p,d in [(left,a),(right,b)]],
                flag_checker_sha256=digest(worker),verifier_sha256=digest(__file__),candidate_orbits=len(a['candidates']),
                full_exact_census_equal=True,matched_by='original full-word marked-code canonical form',
                allowed_differences=['physical logical/check bases','coordinate permutation','schedule','candidate ordering'],
                width_scope='Both schedules verified; equal optimal widths inherited from completed input receipts, without repeating optimality search.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('left',type=Path);p.add_argument('right',type=Path)
    p.add_argument('--flag-checker',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=compare(a.left,a.right,a.flag_checker)
    if a.output.exists():raise ValueError('Refusing to overwrite an equivalence certificate')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,candidate_orbits=result['candidate_orbits'])))


if __name__=='__main__':main()
