"""Replay native physical representatives and retain sorted canonical keys for subsequent coverage reuse."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import argparse
import heapq
import itertools
import json
import struct

from check_arrays import HERE, sha
from extension_action import D2, read
from merge_parent_pilots import entries, ROW


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    assert __debug__
    root=args.root
    proof=read(root/'audit.json')
    prior=D2/'results/restriction10-physical30-pilot-parents'
    assert sha(prior/'sample.json')==proof['old_sample_sha256']
    with (prior/'parents-u32be.bin').open('rb') as f:
        old=set(iter(lambda:f.read(ROW.size),b''))
    assert len(old)==proof['prior_parents_excluded']
    sources=[]
    for rel,pins in sorted(proof['sources'].items()):
        archive=D2/rel
        summary,=archive.parents[1].glob('pilot-result-*.json')
        assert sha(summary)==pins['pilot_sha256'] and sha(archive)==pins['compressed_sha256']
        rec,=[r for r in read(summary)['ranges'] if archive.name==f"{r['start']:09}-{r['count']:05}.jsonl.zst"]
        assert rec['output_sha256']==pins['native_output_sha256']
        sources.append(entries(archive,rec))
    fingerprints={}
    for name,info in proof['buckets'].items():
        folder=root/name; sample=read(folder/'sample.json')
        assert sha(folder/'sample.json')==info['receipt_sha256'] and sha(folder/'parents-u32be.bin')==sample['parents_sha256']
        fingerprints[name]=sample['parents_sha256']
    count=matched=0
    path=root/'covered-canonical-keys-u32be.bin'
    assert not path.exists()
    tmp=path.with_suffix('.writing')
    with ExitStack() as stack,tmp.open('wb') as out:
        files=[stack.enter_context((root/tag/'parents-u32be.bin').open('rb')) for tag in sorted(fingerprints)]
        for key,group in itertools.groupby(heapq.merge(*sources),key=lambda item:item[0]):
            rows=[v for _,v in group]
            if any(v in old for v in rows):
                matched+=1
            else:
                bucket=int.from_bytes(sha256(key).digest()[:4],'little')%len(files)
                assert files[bucket].read(ROW.size)==min(rows)
            out.write(key)
            count+=1
        assert all(f.read(1)==b'' for f in files)
    assert matched==len(old) and count==matched+proof['distinct_new_parents'] and tmp.stat().st_size==count*56
    tmp.replace(path)
    audit=dict(status='PASS',sorted_distinct_canonical_keys=count,prior_pilot_keys=matched,additional_pilot_keys=count-matched,
        encoding='14 unsigned 32-bit words in big-endian canonical-key order',keys_sha256=sha(path),
        source_manifests_sha256=sha(root/'audit.json'),physical_buckets=fingerprints,producer_sha256=sha(Path(__file__)),
        note='Using these keys for exclusion additionally requires complete restriction receipts covering the relevant targets for both parent pilots.')
    (root/'canonical-key-audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(count,matched,count-matched,flush=True)


if __name__=='__main__':
    main()
