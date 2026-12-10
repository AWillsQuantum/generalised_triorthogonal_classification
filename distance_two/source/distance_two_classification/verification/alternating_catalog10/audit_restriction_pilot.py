"""Replay all block receipts, physical witness ancestries and shard boundaries of the length-30 pilot."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import struct

from check_arrays import HERE, sha


def read(path):
    return json.loads(path.read_bytes())


def parent_candidates(parents):
    index=defaultdict(list)
    for rows in parents:
        for pivot in range(11):
            rest=rows[:pivot]+rows[pivot+1:]
            for label in (rest[0],rest[0]^rows[pivot]):
                index[label].append((rest,rows[pivot]))
    return index


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parents',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('shards',type=Path,nargs='+')
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    root=HERE.parents[1]
    sample=read(args.parents/'sample.json')
    physical=args.parents/'parents-u32be.bin'
    assert sample['n']==30 and sha(physical)==sample['parents_sha256']
    parents=list(struct.iter_unpack('>11I',physical.read_bytes()))
    assert len(parents)==sample['parents']
    total=Counter()
    distinct=set()
    descriptors=[]
    cursor=0
    for first,folder in sorted((read(p/'search.json')['first_parent'],p) for p in args.shards):
        run=read(folder/'search.json')
        stage=root/'staging'/folder.name
        meta=read(stage/'manifest.json')
        assert first==cursor==meta['first'] and meta['end']==run['end_parent']
        assert run['identity']['package_sha256']==sha(stage/'manifest.json')
        assert meta['parent_receipt_sha256']==sha(args.parents/'sample.json') and meta['files']['parents-u32be.bin']==sha(physical)
        assert meta['n']==30 and run['status']=='PASS'
        selected=meta.get('four_word_selection',False)
        assert bool(meta.get('parent_normal_orbits'))==bool(run.get('parent_normal_orbits'))
        count_names=['parents','normals','projective']+(['selected_projective'] if selected else [])+['intrinsic10','individually_placed_hits']
        for name,digest in meta['files'].items():assert sha(stage/name)==digest
        lookup={i:k for k,i in struct.iter_unpack('<QI',(stage/'targets.bin').read_bytes())}
        assert len(lookup)*12==(stage/'targets.bin').stat().st_size
        assert run['identity']['target_sha256']==sha(stage/'targets.bin')
        assert run['hits_sha256']==sha(folder/'hits.txt')
        lane_rows={}
        subtotal=[0]*len(count_names)
        starts=list(range(first,meta['end'],meta['block']))
        assert set(map(int,run['parts']))==set(starts)
        for block in starts:
            receipt=folder/f'hits-{block:08}.json'
            hits=receipt.with_suffix('.txt')
            part=read(receipt)
            assert sha(receipt)==run['parts'][str(block)] and sha(hits)==part['sha256']
            count=min(meta['end']-block,meta['block'])
            assert part['identity']==run['identity'] and part['first']==block and part['counts'][:2]==[count,count*2047]
            assert len(part['counts'])==len(count_names) and part['counts'][1:]==sorted(part['counts'][1:],reverse=True)
            candidates=parent_candidates(parents[block:block+count]) if part['counts'][-1] else {}
            block_hits=set()
            for line in hits.open('rb'):
                index,key,*rows=map(int,line.split())
                assert len(rows)==10 and index not in block_hits and lookup[index]==key
                assert any(all(y==z or y==z^pivot for y,z in zip(rows,remaining,strict=True))
                           for remaining,pivot in candidates[rows[0]])
                block_hits.add(index)
                lane_rows.setdefault(index,line)
            assert len(block_hits)==part['counts'][-1]
            subtotal=[x+y for x,y in zip(subtotal,part['counts'],strict=True)]
        assert b''.join(lane_rows.values())==(folder/'hits.txt').read_bytes()
        assert len(lane_rows)==run['resolved'] and subtotal[:-1]==[run['sample'],run['hyperplanes'],run['projective_hyperplanes'],
            *([run['selected_projective_hyperplanes']] if selected else []),run['intrinsic10_hyperplanes']]
        cursor=meta['end'];distinct.update(lane_rows)
        total.update(dict(zip(count_names,subtotal,strict=True)))
        descriptors.append(dict(first=first,end=cursor,run_sha256=sha(folder/'search.json'),directory=str(folder)))
    assert cursor==len(parents)
    output=dict(status='PASS',scope=sample['scope'],distinct_target_classes=len(distinct),**total,
                physical_source_sha256=sha(physical),sample_sha256=sha(args.parents/'sample.json'),shards=descriptors,
                source_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(output,indent=2)+'\n')
    print(total,len(distinct),flush=True)


if __name__=='__main__':main()
