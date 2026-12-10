"""Run exhaustive low-length logical orbit enumeration and exact schedule optimisation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'research/verification'))
sys.path.insert(0, str(ROOT / 'code/code'))
from width import reverse_decision
from protocol_checks import check_matrix, exact_distance_and_coefficient, LogicalTensor


def solve_width(rows, k):
    for threshold in range(k, len(rows) + 1):
        decision = reverse_decision(rows, k, threshold)
        if decision['status'] == 'YES':
            return threshold, decision['schedule']
        if decision['status'] != 'NO':
            raise RuntimeError('Exact width enumeration did not finish')
    raise AssertionError('Full row count must bound compressed width')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', type=Path, default=Path(__file__).with_name('worker'))
    parser.add_argument('--domain', type=Path, default=Path(__file__).with_name('check-spaces-through16.json'))
    parser.add_argument('--maximum-length', type=int, default=16)
    parser.add_argument('--raw-check-through', type=int, default=10)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    identity = dict(worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest(),
                    domain_sha256=hashlib.sha256(args.domain.read_bytes()).hexdigest(),
                    driver_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    maximum_length=args.maximum_length, raw_check_through=args.raw_check_through)
    manifest = args.output / 'run-inputs.json'
    if manifest.exists():
        if json.loads(manifest.read_text()) != identity:
            raise RuntimeError('Output directory belongs to different worker, source or scope')
    elif any(args.output.iterdir()):
        raise RuntimeError('Existing results have no input digest binding')
    else:
        manifest.write_text(json.dumps(identity, indent=2) + '\n')
    domain = json.loads(args.domain.read_text())
    if not 1 <= args.maximum_length <= domain['maximum_length']:
        raise ValueError('Requested cutoff exceeds the certified check-space domain')
    result = dict(schema='d2-small-frontier-v1', maximum_length=args.maximum_length,
                  domain_sha256=hashlib.sha256(args.domain.read_bytes()).hexdigest(),
                  worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest(),
                  min_distance=2, max_distance=2, partition='nonzero intrinsic output tensor up to CNOT+S',
                  minimised_costs=['n','N','w'], censuses=[], protocols=[])
    started = time.monotonic()
    for checks in domain['check_spaces']:
        n = checks['n']
        if n > args.maximum_length:
            continue
        # The mixed trilinear equations make R totally isotropic for a
        # nonsingular diagonal form over a characteristic-two extension field.
        # Therefore N=k+r <= floor(n/2). Include one empty successor level
        # as an independent check of that bound in this small domain.
        for q in range(1, n // 2 - checks['r'] + 2):
            command = [str(args.worker),str(n),str(q),'orbits',*map(str,checks['check_rows'])]
            path = args.output / f"{checks['id']}-q{q}.jsonl"
            if path.exists():
                text = path.read_text()
            else:
                text = subprocess.check_output(command, text=True)
                temporary = path.with_suffix('.partial')
                temporary.write_text(text)
                temporary.replace(path)
            records = [json.loads(line) for line in text.splitlines()]
            census = records[-1]
            assert census['kind']=='census' and census['n']==n and census['k']==q
            if n <= args.raw_check_through:
                raw_command = command[:3]+['raw']+command[4:]
                raw = subprocess.check_output(raw_command,text=True)
                raw_records=[json.loads(line) for line in raw.splitlines()]
                assert raw_records[-1]['weighted_subspaces']==census['weighted_subspaces']
                assert sum(row['orbit_size'] for row in records[:-1])==len(raw_records)-1
                (args.output / f"{checks['id']}-q{q}-raw.jsonl").write_text(raw)
            census['check_space_id']=checks['id']
            result['censuses'].append(census)
            for row in records[:-1]:
                masks=row.pop('logical_rows')+row.pop('check_rows')
                rows=[format(x,f'0{n}b')[::-1] for x in masks]
                _,columns=check_matrix(rows,q)
                distance,coefficient=exact_distance_and_coefficient(columns,q)
                assert distance==2 and coefficient==row['error_coefficient']
                w,schedule=solve_width(rows,q)
                row.update(N=len(rows),w=w,generator_matrix_rows=rows,schedule=schedule)
                row['output_id']=('Q' if row['canonicalization']=='lexicographic' else 'GQ')+str(row['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in row['output_words'])
                row.pop('kind')
                key=row['output_id']
                costs=(n,len(rows),w)
                same=[old for old in result['protocols'] if old['output_id']==key]
                if any(all(old[c]<=v for c,v in zip(('n','N','w'),costs)) for old in same):
                    continue
                result['protocols']=[old for old in result['protocols'] if old['output_id']!=key or not all(v<=old[c] for c,v in zip(('n','N','w'),costs))]
                result['protocols'].append(row)
            print(checks['id'],q,census['representatives'],'orbits',len(records)-1,'projective nonzero',flush=True)
            (args.output/'progress.json').write_text(json.dumps(result,indent=2)+'\n')
            if q > n // 2 - checks['r']:
                assert not census['representatives']
    result['protocols'].sort(key=lambda p:(p['intrinsic_k'],p['output_id'],p['n'],p['N'],p['w']))
    result['elapsed_seconds']=time.monotonic()-started
    (args.output/'frontier.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Complete',args.maximum_length,len(result['protocols']),'frontier triples',flush=True)


if __name__=='__main__':
    main()
