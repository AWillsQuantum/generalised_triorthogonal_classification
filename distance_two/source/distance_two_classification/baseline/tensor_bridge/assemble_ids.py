"""Verify the physical anchor and legacy canonicalization for every bridge key."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from bridge import D2,HERE,check_basis,key,read,sha,verified_registry
sys.path.insert(0,str(D2/'baseline/staged_production'))
from candidate import inputs_for,cached


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('members','anchors','resolved','output'):p.add_argument(name,type=Path)
    args=p.parse_args();assert __debug__ and not args.output.exists()
    member=read(args.members/'publication.json');publication=read(args.anchors/'publication.json')
    assert sha(args.members/'publication.json')==publication['members_sha256']
    result={};registry_sources={}
    for name,digest in publication['registries'].items():
        f=HERE/name;assert sha(f)==digest
        registry=verified_registry(f);registry_sources[name]=digest
        for tag,r in registry['groups'].items():
            if tag in publication['known_groups']:
                result[tag]=dict(output_id=r['output_id'],output_words=r['output_words'],intrinsic_k=r['intrinsic_k'],
                                 canonicalization=r['canonicalization'],authority=['registry',name])
    assert set(result)==set(publication['known_groups'])
    tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    direct_worker_sha=sha(tensor);build_sha=sha(tensor.with_suffix('.build.json'))
    shards={};files={}
    for f in sorted(args.resolved.glob('complete-*.json')):
        sh=read(f)
        assert sh['schema']=='d2-cross-task-direct-legacy-anchor-shard-v1'
        assert sh['common']['input_sha256']==publication['needed_sha256']
        assert sh['common']['worker_sha256']==direct_worker_sha and sh['common']['worker_build_sha256']==build_sha
        assert sh['common']['driver_sha256']==sha(HERE/'resolve_anchors.py')
        for tag,d in sh['receipts'].items():
            assert tag not in files;files[tag]=d
        shards[f.name]=sha(f)
    for mode in ('needed','existing'):
        inp=args.anchors/(mode+'.json');assert sha(inp)==publication[mode+'_sha256']
        records=read(inp)
        if mode=='needed':assert records.keys()==files.keys()
        for tag,r in records.items():
            assert tag not in result and tag==r['projection']
            source=D2/r['raw_level'];assert sha(source)==r['raw_sha256']
            raw=json.loads(source.read_bytes().splitlines()[r['ordinal']])
            assert r['logical_rows']==raw['logical_rows'] and r['q']==raw['intrinsic_k']
            check_basis(raw,tag,r['basis'])
            if mode=='existing':
                cap=read(source.parent/'complete.json')['inputs']
                binding=dict(inputs=dict(domain_sha256=cap['domain_sha256'],worker_sha256=cap['binary_sha256']),stdout_sha256=r['raw_sha256'])
                f=D2/r['legacy_cache'];assert sha(f)==r['legacy_cache_sha256']
                v=cached(f,inputs_for(raw,binding,'canonical',tensor))['result'];assert v==r['result']
                authority=['existing',r['legacy_cache_sha256']]
            else:
                f=args.resolved/(hashlib.sha256(tag.encode()).hexdigest()+'.json');assert sha(f)==files[tag]
                doc=read(f);identity=doc['identity']
                assert identity['input_sha256']==publication['needed_sha256'] and identity['worker_sha256']==direct_worker_sha
                assert identity['worker_build_sha256']==build_sha and identity['driver_sha256']==sha(HERE/'resolve_anchors.py')
                assert identity['tag']==tag and identity['q']==r['q'] and identity['logical_rows']==r['logical_rows']
                v=doc['result'];authority=['direct',sha(f)]
            q=v['intrinsic_k']
            assert q==r['q'] and v['canonicalization']==('lexicographic' if q<=6 else 'pairing-product-graph-v1')
            result[tag]=dict(v,output_id=('Q' if q<=6 else 'GQ')+key(q,v['output_words']),authority=authority)
    assert result.keys()==member['keys'].keys()
    hist=Counter(r['output_id'] for r in result.values())
    output=dict(schema='d2-cross-task-complete-output-map-v1',status='PASS',n=member['n'],keys=len(result),
                outputs=len(hist),physical_orbits=member['candidate_orbits'],members_sha256=sha(args.members/'publication.json'),
                inventory_sha256=member['inventory_sha256'],selection_sha256=sha(args.anchors/'publication.json'),
                scientific_registries=registry_sources,legacy_shards=shards,source_sha256=sha(Path(__file__)),groups=result)
    args.output.write_text(json.dumps(output,separators=(',',':'),sort_keys=True)+'\n')
    print(len(result),len(hist),member['candidate_orbits'],flush=True)


if __name__=='__main__':main()
