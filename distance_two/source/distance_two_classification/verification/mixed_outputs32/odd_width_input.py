"""Build disjoint exact-width input streams for the verified nonzero-diagonal physical orbits."""
import argparse
from collections import Counter
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import sys

from group_raw import read,sha

D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import terms


def diagonal(tag,masks):
    qs,packed=tag.split('_')
    first=sum(int(packed[i:i+16],16)<<(4*i) for i in range(0,len(packed),16))
    return bool(first & masks[int(qs)])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('inventory','members','audit','domain','output'):p.add_argument(name,type=Path)
    p.add_argument('--buckets',type=int,default=128);args=p.parse_args()
    assert __debug__ and not args.output.exists() and args.buckets>0
    inv=read(args.inventory);membership=read(args.members/'publication.json')
    norm=json.loads(gzip.decompress(args.audit.read_bytes()));dom=read(args.domain)
    assert inv['status']==membership['status']==norm['status']==dom['status']=='PASS'
    assert norm['raw_inventory_sha256']==dom['physical_inventory_sha256']==sha(args.inventory)==membership['inventory_sha256']
    assert norm['membership_sha256']==sha(args.members/'publication.json')
    masks={q:sum(1<<i for i,(a,b,c) in enumerate(terms(q)) if a==b==c) for q in range(1,17)}
    assert not any(diagonal(tag,masks) for tag in norm['unbounded'])
    strong=sorted(tag for tag in norm['bounded'] if diagonal(tag,masks))
    compact={k:i for i,k in enumerate(strong)}
    classes_expected={compact[k]:norm['bounded'][k][0] for k in strong}
    mapping={};all_keys=set()
    for folder,digest in norm['input_runs'].items():
        root=D2/folder;proof=read(root/'normalization.json');assert sha(root/'normalization.json')==digest
        for start,h in proof['blocks'].items():
            part=root/f'block-{int(start):08}.jsonl.gz';assert sha(part)==h
            for line in gzip.decompress(part.read_bytes()).splitlines():
                tag,r=json.loads(line);assert tag not in all_keys;all_keys.add(tag)
                if not diagonal(tag,masks):continue
                assert r['bounded']
                new=str(r['q'])+'_'+''.join(f'{x:016x}' for x in r['words']);mapping[tag]=compact[new]
    assert all_keys==membership['keys'].keys()
    possible=set(dom['possibly_nonzero_diagonal_indices']);rows=Counter();costs=Counter()
    out=args.output;out.mkdir(parents=True)
    filenames=[f'width-{i:03}.txt.gz' for i in range(args.buckets)]
    with ExitStack() as files:
        streams=[files.enter_context(gzip.GzipFile(filename=str(out/name),mode='wb',compresslevel=2,mtime=0)) for name in filenames]
        for idstring,(raw_path,raw_sha,total) in inv['tasks'].items():
            idx=int(idstring)
            if not total or idx not in possible:continue
            src=D2/raw_path;assert sha(src)==raw_sha
            mem=args.members/f'task-{idx:08}.json.gz';assert sha(mem)==membership['receipts'][idstring]
            m=json.loads(gzip.decompress(mem.read_bytes()))
            assert m['identity']['raw_sha256']==raw_sha and len(m['members'])==total
            with src.open() as raw:
                for j,(tag,basis) in enumerate(m['members']):
                    r=json.loads(raw.readline());assert r['kind']=='raw_candidate' and r['n']==32 and r['r']>=2
                    is_odd=any(v.bit_count()%2 for v in r['logical_rows']);assert is_odd==(tag in mapping)
                    if not is_odd:continue
                    index=mapping[tag];q=r['intrinsic_k'];k=r['k'];h=r['r']
                    assert q==len(basis) and h>=3
                    record=[index,idx,j,32,k,h,*r['logical_rows'],*r['check_rows']]
                    streams[index%args.buckets].write((' '.join(map(str,record))+'\n').encode())
                    rows[index]+=1;costs[k+h]+=1
                assert json.loads(raw.readline())['nonzero_representatives']==total and not raw.readline()
    assert rows==classes_expected
    remaining={str(i) for v in dom['physical_streams_outstanding'].values() for i in v}
    assert remaining=={str(i) for i in possible if str(i) not in inv['tasks']}
    result=dict(status='PASS',n=32,diagonal_nonzero=True,covered_tasks=len(possible)-len(remaining),
                missing_tasks=sorted(map(int,remaining)),physical_orbits=sum(rows.values()),classes=strong,counts=classes_expected,
                number_of_buckets=args.buckets,files={name:sha(out/name) for name in filenames},physical_by_full_footprint=costs,
                inventory_sha256=sha(args.inventory),members_sha256=sha(args.members/'publication.json'),normalization_sha256=sha(args.audit),
                domain_sha256=sha(args.domain),source_sha256=sha(Path(__file__)))
    (out/'manifest.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(strong),sum(rows.values()),len(remaining),flush=True)


if __name__=='__main__':main()
