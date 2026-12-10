"""Check each available ordinary overlap against the independently pruned indexed census."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2/'baseline/projective_nonunit'))
from capture import encoded, sha
sys.path.insert(0, str(D2/'baseline/staged_production'))
from candidate import load_level


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    src = args.snapshot.resolve()
    plan = json.loads((src/'plan.json').read_bytes())
    n = plan['n']
    assert __debug__ and src.name == 'wide-' + sha(src/'manifest.sha256')[:16] and not args.output.exists()
    for line in (src/'manifest.sha256').read_text().splitlines():
        digest,name = line.split()
        assert sha(src/name) == digest
    ordinary = {}
    for site in ('engaging','perlmutter'):
        for campaign in sorted((D2/'results'/site).glob('indexed-*')):
            for old in sorted(campaign.glob(f'raw-cache/n{n}-*/q*.receipt.json')):
                h = old.parent.name
                ordinary.setdefault((h, int(old.name[1:3])), []).append(old)
    compared = {}
    for lane, descriptor in plan['lanes'].items():
        lane_file = src/(lane+'.json')
        selection = json.loads(lane_file.read_bytes())
        lane_sha = sha(lane_file)
        raw_root = D2/'results'
        if descriptor['site'] != 'laptop':
            raw_root /= 'laptop'
        raw_root /= src.name+'-'+lane
        for g in selection['groups']:
            h = g['check_space_id']
            folder = raw_root/h
            proof_file = folder/'complete.json'
            if not proof_file.exists():
                continue
            proof = json.loads(proof_file.read_bytes())
            identity = proof['inputs']
            assert identity['domain_sha256'] == selection['domain_sha256'] and identity['lane_sha256'] == lane_sha
            assert identity['required_tasks'] == g['tasks'] and identity['check_space_id'] == h
            for name, digest in proof['levels'].items():
                k = int(name[1:3])
                paths = ordinary.get((h,k),[])
                if not paths: continue
                level = folder/name
                assert sha(level) == digest
                projective = [json.loads(line) for line in level.open()]
                census = projective.pop()
                new_set = Counter(map(encoded,projective))
                assert len(new_set) == len(projective) == census['nonzero_representatives']
                assert census['kind'] == 'projective_census' and census['k'] == k and census['n'] == n
                refs = []
                for receipt in paths:
                    raw_file = receipt.with_name(name)
                    record, rows, full = load_level(raw_file)
                    assert record['inputs']['domain_sha256'] == identity['domain_sha256']
                    assert all(record['inputs'][f] == identity[f] for f in ('check_space_id','n','check_rows'))
                    assert all(full[f] == census[f] for f in ('weighted_projective','projective_representatives',
                            'nonzero_representatives','weighted_nonzero','k','n','r','quotient_dimension'))
                    assert Counter(map(encoded, rows)) == new_set, (h,k,receipt)
                    refs.append([str(receipt.relative_to(D2)),sha(receipt),record['stdout_sha256']])
                label = f'{h}/q{k:02}'
                assert label not in compared
                compared[label] = dict(ordinary=refs, pruned_sha256=digest, nonzero=len(new_set))
    assert compared
    summary = dict(schema='d2-ordinary-vs-projective-exact-physical-overlap-v1', status='PASS',n=n,
                   levels=len(compared),nonzero_orbits=sum(v['nonzero'] for v in compared.values()),
                   ordinary_receipts=sum(len(v['ordinary']) for v in compared.values()),
                   source_sha256=sha(Path(__file__)), snapshot=src.name, comparisons=compared)
    args.output.write_bytes(encoded(summary))
    print(summary['levels'], summary['nonzero_orbits'], summary['ordinary_receipts'], flush=True)


if __name__ == '__main__':
    main()
