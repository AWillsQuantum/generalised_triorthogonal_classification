"""Extend a verified laptop census with original, source-checked cluster receipts."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from audit_indexed_raw import D2, HERE, Domain, read, sha


def check_build(directory, snapshot, local_build):
    exe = directory / 'raw-projective-wide'
    description = exe.with_suffix('.build.json')
    data = read(description)
    sources = data['inputs']['sources']
    assert sources == local_build['inputs']['sources']
    assert all(sha(directory / name) == digest for name, digest in sources.items())
    assert data['inputs']['builder_sha256'] == sha(snapshot/'build.py')
    assert data['inputs']['span_fragment_sha256'] == sha(snapshot/'high_rank.inc')
    assert data['binary_sha256'] == sha(exe)
    return data['binary_sha256'], sha(description)


def raw_level(path, expected_digest, task, physical):
    assert sha(path) == expected_digest
    rows = [json.loads(line) for line in path.open()]
    census = rows.pop()
    assert census['kind'] == 'projective_census' and census['mode'] == 'orbits'
    assert all(census[field] == task[field] for field in ('n','k','r'))
    assert len(rows) == census['nonzero_representatives'] <= census['projective_representatives'] <= census['visited_representatives']
    mass = sum(row['orbit_size'] for row in rows)
    assert mass == census['weighted_nonzero'] <= census['weighted_projective'] <= census['weighted_visited_subspaces']
    dimensions = Counter()
    for row in rows:
        assert row['kind'] == 'raw_candidate' and row['orbit_size'] > 0
        assert all(row[f] == task[f] for f in ('n','k','r','check_rows'))
        assert len(row['logical_rows']) == task['k']
        fields = [row[f] for f in ('n','k','r','d_Z','error_coefficient','intrinsic_k')]
        physical.write(' '.join(map(str, [*fields,*row['logical_rows'],*row['check_rows']]))+'\n')
        dimensions[row['intrinsic_k']] += 1
    return len(rows), mass, dimensions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('snapshot','laptop','output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--site', nargs=2, metavar=('SITE','BUILD_DIRECTORY'), action='append', required=True)
    parser.add_argument('--engaging-replays', type=Path)
    args = parser.parse_args()
    assert __debug__ and not args.output.exists()
    snap = args.snapshot.resolve()
    assert snap.name == 'wide-'+sha(snap/'manifest.sha256')[:16]
    for line in (snap/'manifest.sha256').read_text().splitlines():
        digest, name = line.split()
        assert sha(snap/name) == digest
    plan = read(snap/'plan.json')
    n = plan['n']
    base = read(args.laptop)
    assert base['schema'] == 'd2-wide-indexed-projective-physical-census-v1' and base['n'] == n
    assert base['status'] == 'PASS' and base['auditor_sha256'] == sha(HERE/'audit_indexed_raw.py')
    assert base['snapshot_sha256'] == sha(snap/'manifest.sha256')
    seal = D2/'verification/indexed_domain/selected32-33-audit.json'
    assert sha(seal) == plan['selection_audit_sha256'] == base['selection_sha256']
    pinned = next(item for item in read(seal)['lengths'] if item['n'] == n)
    groups_file = D2/f'data/selected{n}-complete/groups.jsonl'
    assert sha(groups_file) == pinned['selection_groups_sha256']
    selected = {t['index']:t for line in groups_file.open() for packet in json.loads(line)['task_packets']
                if (t := packet['task'])['r'] > 1}
    tasks = dict(base['tasks'])
    assert set(map(int,tasks)) <= selected.keys() and len(selected) == base['required_nonunit']
    checks = set()
    for index, (filename, digest, count) in tasks.items():
        assert sha(D2/filename) == digest
        checks.add(selected[int(index)]['check_space_id'])
    assert len(checks) == base['checks']
    local_build = read(D2/'baseline/projective_wide/build-local/raw-projective-wide.build.json')
    local_binary = D2/'baseline/projective_wide/build-local/raw-projective-wide'
    assert local_build['binary_sha256'] == sha(local_binary) == read(snap/'controls-v1.json')['workers'][local_binary.name]
    builds = {site:check_build(Path(folder), snap, local_build) for site,folder in args.site}
    assert len(builds) == len(args.site) and set(builds) <= {'perlmutter','engaging'}
    dimensions = Counter({int(k):v for k,v in base['intrinsic_dimensions'].items()})
    mass = base['weighted_nonzero_sum_across_tasks']
    exe = HERE/'physical-build'/('physical-'+sha(HERE/'check_physical.cpp')[:16])
    assert sha(exe) == base['independent_physical_checker']['binary']
    audited, overlapping, extra, receipts = 0, 0, 0, {}
    domain_digest = read(groups_file.parent/'publication.json')['scientific_domain_sha256']
    lanes = [(name, meta['site']) for name,meta in plan['lanes'].items()]
    if args.engaging_replays:
        task_home=read(D2/'cluster/config.json')['clusters']['engaging']['home']
        for name,job in read(args.engaging_replays).items():
            registration=read(D2/f'cluster/submission-engaging-{job}.json')
            assert registration['job_id']==job and registration['cluster']=='engaging' and registration['snapshot']==snap.name
            assert registration['command'][-6:]==[task_home+'/source/'+snap.name+'/launch.sbatch','engaging',snap.name,name,'2','4']
            assert plan['lanes'][name]['site']=='perlmutter' and name.endswith(tuple(f'{i:02}' for i in range(1,16,2)))
            lanes.append((name,'engaging'))
    assert len(set(lanes))==len(lanes)
    with Domain(D2/f'data/tasks{n}-indexed', domain_digest, pinned['index_manifest_sha256']) as domain, \
            subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as physical:
        for lane, site in lanes:
            if site not in builds:
                continue
            configuration = snap/(lane+'.json')
            lane_sha = sha(configuration)
            spec = read(configuration)
            assert spec['domain_sha256'] == domain_digest
            for group in spec['groups']:
                check = group['check_space_id']
                directory = D2/'results'/site/(snap.name+'-'+lane)/check
                receipt = directory/'complete.json'
                if not receipt.exists():
                    continue
                cap = read(receipt)
                inputs = cap['inputs']
                assert cap['schema'] == 'd2-coincident-column-projective-levels-v1'
                assert (inputs['binary_sha256'],inputs['build_sha256']) == builds[site]
                assert inputs['driver_sha256'] == sha(snap/'capture.py') and inputs['lane_sha256'] == lane_sha
                assert inputs['domain_sha256'] == domain_digest and inputs['required_tasks'] == group['tasks']
                assert inputs['check_space_id'] == check and inputs['n'] == n
                assert inputs['target_k'] == max(t['k'] for t in group['tasks'])
                assert set(cap['levels']) == {f'q{k:02}.jsonl' for k in range(1, inputs['target_k']+1)}
                for name, digest in cap['levels'].items():
                    assert sha(directory/name) == digest
                checks.add(check)
                receipts[str(receipt.relative_to(D2))] = sha(receipt)
                for task in group['tasks']:
                    idx = task['index']
                    assert selected[idx] == domain.lookup(idx) == task
                    assert inputs['check_rows'] == task['check_rows'] and check == task['check_space_id']
                    name = 'q%02d.jsonl'%task['k']
                    path = directory/name
                    digest = cap['levels'][name]
                    if str(idx) in tasks:
                        assert tasks[str(idx)][1] == digest, (idx, site)
                        overlapping += 1
                        continue
                    count, weight, counts = raw_level(path, digest, task, physical.stdin)
                    tasks[str(idx)] = [str(path.relative_to(D2)),digest,count]
                    mass += weight
                    dimensions.update(counts)
                    audited += count
                    extra += 1
        physical.stdin.close()
        assert int(physical.stdout.read()) == audited and physical.wait() == 0
    assert sum(dimensions.values()) == sum(row[2] for row in tasks.values()) == base['candidate_orbits']+audited
    result = dict(base, schema='d2-mixed-site-physical-census-v1', checks=len(checks), nonunit_tasks=len(tasks),
                  complete_nonunit=len(tasks)==len(selected), complete_raw_length=len(tasks)==pinned['retained_tasks'],
                  candidate_orbits=sum(dimensions.values()), weighted_nonzero_sum_across_tasks=mass,
                  intrinsic_dimensions=dimensions, tasks=tasks, laptop_inventory_sha256=sha(args.laptop),
                  cluster_builds=builds, cluster_receipts=receipts, cross_site_identical_levels=overlapping,
                  replay_registry_sha256=sha(args.engaging_replays) if args.engaging_replays else None,
                  additional_levels=extra, additional_orbits=audited, auditor_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(checks),len(tasks),result['candidate_orbits'],overlapping, flush=True)


if __name__ == '__main__':
    main()
