"""Extend a completed normalization audit to additional physical tensors and multiplicities."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path

from audit_normal import D2, check_block, read, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('previous_members','previous_audit','members','output'):
        parser.add_argument(field,type=Path)
    parser.add_argument('additional_runs',nargs='*',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    a=parser.parse_args()
    assert __debug__ and not a.output.exists() and a.workers>0
    prev=json.loads(gzip.decompress(a.previous_audit.read_bytes()))
    old=read(a.previous_members/'publication.json')
    new=read(a.members/'publication.json')
    assert prev['status']==old['status']==new['status']=='PASS'
    assert prev['membership_sha256']==sha(a.previous_members/'publication.json')
    assert prev['auditor_sha256']==sha(Path(__file__).with_name('audit_normal.py'))
    assert prev['algebra_sha256']==sha(D2/'verification/intrinsic_normalization/independent_audit.py')
    assert all(new['receipts'][i]==d for i,d in old['receipts'].items())
    assert old['keys'].keys()<=new['keys'].keys() and all(new['keys'][k]>=v for k,v in old['keys'].items())
    counts=Counter()
    bounded_alt={};unbounded={};used=set();runs={};old_groups=Counter()
    def add(tag,canonical,alternating):
        assert tag not in used;used.add(tag)
        if canonical is None:
            unbounded[tag]=dict(alternating=alternating,physical=new['keys'][tag])
        else:
            counts[canonical]+=new['keys'][tag]
            assert bounded_alt.setdefault(canonical,alternating)==alternating
    for name,digest in prev['input_runs'].items():
        directory=D2/name
        info=directory/'normalization.json';assert sha(info)==digest;runs[name]=digest
        for start,h in read(info)['blocks'].items():
            file=directory/f'block-{int(start):08}.jsonl.gz';assert sha(file)==h
            for line in gzip.decompress(file.read_bytes()).splitlines():
                tag,item=json.loads(line)
                if item['bounded']:
                    key=str(item['q'])+'_'+''.join(f'{w:016x}' for w in item['words'])
                    old_groups[key]+=old['keys'][tag]
                    add(tag,key,prev['bounded'][key][1])
                else:
                    assert old['keys'][tag]==prev['unbounded'][tag]['physical']
                    add(tag,None,prev['unbounded'][tag]['alternating'])
    assert used==old['keys'].keys() and old_groups=={k:v[0] for k,v in prev['bounded'].items()}
    assert unbounded.keys()==prev['unbounded'].keys()
    jobs=[]
    for directory in a.additional_runs:
        info=directory/'normalization.json';audit=read(info);stage=D2/'staging'/directory.name
        meta=read(stage/'keys.json');keyfile=stage/'keys.txt.gz'
        assert audit['status']=='PASS' and audit['input_sha256']==meta['keys_sha256']==sha(keyfile)
        assert audit['input_description_sha256']==sha(stage/'keys.json') and audit['source_sha256']==sha(stage/'normalize_keys.py')
        assert meta['normalizer_source_sha256']==sha(D2/'verification/intrinsic_normalization/normalize.cpp')
        assert meta['binary_sha256']==audit['native_sha256'] and meta['build_sha256']==audit['build_sha256']
        keys=gzip.decompress(keyfile.read_bytes()).decode().splitlines()
        assert len(keys)==len(set(keys))==audit['keys']==meta['keys'] and used.isdisjoint(keys)
        starts=set(range(0,len(keys),128));assert starts=={int(i) for i in audit['blocks']}
        for s in sorted(starts):
            jobs.append((directory/f'block-{s:08}.jsonl.gz',audit['blocks'][str(s)],keys[s:s+128]))
        name=str(directory.resolve().relative_to(D2));assert name not in runs;runs[name]=sha(info)
    with ProcessPoolExecutor(max_workers=a.workers) as executor:
        for block in executor.map(check_block,jobs,chunksize=1):
            for tag,key,alternating in block:add(tag,key,alternating)
    assert used==new['keys'].keys() and sum(counts.values())+sum(v['physical'] for v in unbounded.values())==new['candidate_orbits']
    report=dict(status='PASS',n=32,complete_physical_length=new['complete_physical_length'],
                membership_sha256=sha(a.members/'publication.json'),raw_inventory_sha256=new['inventory_sha256'],
                input_runs=runs,verified_weak_keys=len(used),physical_candidates=new['candidate_orbits'],
                bounded_outputs=len(counts),nonalternating_bounded_outputs=sum(not v for v in bounded_alt.values()),
                bounded={k:[v,bounded_alt[k]] for k,v in sorted(counts.items())},unbounded=unbounded,
                reused_explicit_basis_checks=len(old['keys']),additional_weak_keys=len(used)-len(old['keys']),
                previous_audit_sha256=sha(a.previous_audit),auditor_sha256=sha(Path(__file__)),
                additional_basis_checker_sha256=sha(Path(__file__).with_name('audit_normal.py')),algebra_sha256=prev['algebra_sha256'])
    a.output.write_bytes(gzip.compress(json.dumps(report,separators=(',',':')).encode(),mtime=0))
    print(len(used),len(counts),len(unbounded),new['candidate_orbits'],flush=True)


if __name__=='__main__':
    main()
