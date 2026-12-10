"""Summarize completed raw levels in a staged interval, keeping replica counts separate."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path)
    p.add_argument('selection', type=Path)
    p.add_argument('length', type=int)
    p.add_argument('campaigns', nargs='+', type=Path)
    args = p.parse_args()
    source = args.domain.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    selection = json.loads(args.selection.read_bytes())
    assert selection['manifest_sha256'] == digest
    domain = json.loads(source)
    tasks = {(t['check_space_id'], t['k']):t for i in selection['task_indices']
             if (t:=domain['tasks'][i])['n'] == args.length}
    complete = {}
    counts = {}
    for campaign in sorted(args.campaigns):
        if not campaign.is_dir():
            raise ValueError(f'Missing campaign {campaign}')
        found = Counter()
        levels = Counter()
        for file in (campaign/'raw-cache').glob('*/q*.receipt.json'):
            item = json.loads(file.read_bytes())
            data = item['inputs']
            key = (data['check_space_id'], data['k'])
            if key not in tasks:
                continue
            t = tasks[key]
            assert data['domain_sha256'] == digest and all(t[k] == data[k] for k in ('n','r','k','check_rows'))
            census = item['census']
            if key in complete and complete[key] != census:
                raise ValueError(f'Different scientific census for {key} at {file}')
            complete[key] = census
            found['complete_levels'] += 1
            found['raw_candidates'] += census['nonzero_representatives']
            levels[t['k']] += 1
        counts[campaign.name] = dict(found, levels=levels)
    missing = Counter(k for h,k in set(tasks)-set(complete))
    print(json.dumps(dict(as_of_utc=datetime.now(timezone.utc).isoformat(), length=args.length, domain_sha256=digest,
                    retained_levels=len(tasks), complete_distinct_levels=len(complete),
                    distinct_raw_candidates=sum(x['nonzero_representatives'] for x in complete.values()),
                    missing_by_physical_dimension=missing, per_campaign=counts), indent=2))


if __name__ == '__main__':
    main()
