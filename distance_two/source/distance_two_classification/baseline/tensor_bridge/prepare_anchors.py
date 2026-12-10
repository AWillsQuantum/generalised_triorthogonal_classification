"""Freeze one physical representative for each cross-task tensor lacking a legacy anchor."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

from bridge import D2, HERE, check_basis, read, sha, verified_registry
sys.path.insert(0,str(D2/'baseline/staged_production'))
from candidate import cached, inputs_for


def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inventory',type=Path);p.add_argument('members',type=Path)
    p.add_argument('direct_resolution',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();assert __debug__ and not args.output.exists()
    coverage=read(args.inventory);index=read(args.members/'publication.json')
    assert coverage['status']=='PASS' and sha(args.inventory)==index['inventory_sha256']
    registries=sorted(HERE.glob('registry-q*.json'));known={}
    for path in registries:
        reg=verified_registry(path)
        assert not known.keys()&reg['groups'].keys()
        known.update(reg['groups'])
    wanted={tag for tag in index['keys'] if tag not in known}
    tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    anchors={};direct={}
    for idx,h in index['receipts'].items():
        if h is None:continue
        member_path=args.members/f'task-{int(idx):08}.json.gz';assert sha(member_path)==h
        members=json.loads(gzip.decompress(member_path.read_bytes()))
        location,raw_sha,count=coverage['tasks'][idx]
        assert members['identity']['raw_file']==location and members['identity']['raw_sha256']==raw_sha
        raw_path=D2/location
        relevant=[(i,tag,basis) for i,(tag,basis) in enumerate(members['members']) if tag in wanted and tag not in direct]
        if not relevant:continue
        assert sha(raw_path)==raw_sha
        values=[json.loads(line) for line in raw_path.open()]
        cap=read(raw_path.parent/'complete.json')['inputs']
        binding=dict(inputs=dict(domain_sha256=cap['domain_sha256'],worker_sha256=cap['binary_sha256']),stdout_sha256=raw_sha)
        for i,tag,basis in relevant:
            raw=values[i]
            candidate_dir=args.direct_resolution/'candidate-cache'/cap['check_space_id']/f"q{raw['k']:02}"
            cache_file=candidate_dir/f'candidate-{i:08}-canonical.json'
            if tag in anchors and not cache_file.is_file():continue
            record=dict(task=int(idx),ordinal=i,raw_level=location,raw_sha256=raw_sha,
                        projection=tag,basis=basis,logical_rows=raw['logical_rows'],q=raw['intrinsic_k'])
            check_basis(raw,tag,basis)
            if cache_file.is_file():
                value=cached(cache_file,inputs_for(raw,binding,'canonical',tensor))
                assert value and value['result']['intrinsic_k']==raw['intrinsic_k']
                record.update(result=value['result'],legacy_cache=str(cache_file.resolve().relative_to(D2)),
                              legacy_cache_sha256=sha(cache_file))
                direct[tag]=record
            elif tag not in anchors:
                anchors[tag]=record
    assert set(anchors)|set(direct)==wanted
    todo={tag:r for tag,r in sorted(anchors.items()) if tag not in direct}
    args.output.mkdir(parents=True)
    (args.output/'needed.json').write_bytes(encoded(todo))
    (args.output/'existing.json').write_bytes(encoded(direct))
    public=dict(schema='d2-cross-task-legacy-anchor-selection-v1',n=coverage['n'],source_sha256=sha(Path(__file__)),
                inventory_sha256=sha(args.inventory),members_sha256=sha(args.members/'publication.json'),
                registries={p.name:sha(p) for p in registries},worker_sha256=sha(tensor),
                known_groups=sorted(set(index['keys'])&set(known)),existing_sha256=sha(args.output/'existing.json'),
                needed_sha256=sha(args.output/'needed.json'),existing_direct=len(direct),needed=len(todo))
    (args.output/'publication.json').write_bytes(encoded(public))
    print(len(public['known_groups']),len(direct),len(todo),flush=True)


if __name__=='__main__':
    main()
