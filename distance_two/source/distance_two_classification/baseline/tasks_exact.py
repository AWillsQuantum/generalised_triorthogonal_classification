"""Expand a complete check-space domain into all logical dimensions in a length interval."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--minimum-length', type=int, required=True)
    p.add_argument('--maximum-length', type=int, required=True)
    p.add_argument('--supported-logical-dimension', type=int, default=11)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    source = json.loads(args.source.read_text())
    if source['schema'] != 'd2-complete-check-domain-v1':
        raise ValueError('A complete general check-space domain is required')
    if not source['minimum_length'] <= args.minimum_length <= args.maximum_length <= source['maximum_length']:
        raise ValueError('Requested interval extends outside the complete check domain')
    checks = [c for c in source['check_spaces'] if args.minimum_length <= c['n'] <= args.maximum_length]
    tasks = []
    for check in checks:
        n, r = check['n'], check['r']
        points = [sum(((row >> j) & 1) << i for i, row in enumerate(check['check_rows']))
                  for j in range(n)]
        if 0 in points or len(set(points)) == n:
            raise ValueError('General domain contains a zero or all-distinct syndrome check space')
        for q in range(1, n//2-r+1):
            tasks.append(dict(index=len(tasks), check_space_id=check['id'], n=n, r=r, k=q,
                              check_rows=check['check_rows'], supported=q <= args.supported_logical_dimension))
    result = dict(schema='d2-logical-task-domain-v1',
                  sources={str(args.source): hashlib.sha256(args.source.read_bytes()).hexdigest()},
                  minimum_length=args.minimum_length, maximum_length=args.maximum_length,
                  check_spaces=checks, tasks=tasks,
                  supported_logical_dimension=args.supported_logical_dimension,
                  unsupported_tasks=[t['index'] for t in tasks if not t['supported']],
                  logical_dimension_bound='N=k+r<=floor(n/2)',
                  check_space_counts_by_length={str(n): sum(c['n'] == n for c in checks)
                                                for n in range(args.minimum_length, args.maximum_length+1)})
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(len(checks), 'check spaces;', len(tasks), 'logical tasks;',
          len(result['unsupported_tasks']), 'unsupported;', dict(Counter(t['n'] for t in tasks)))


if __name__ == '__main__':
    main()
