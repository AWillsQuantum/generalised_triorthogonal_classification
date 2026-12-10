"""Merge sorted native pilot streams into disjoint parent samples for positive length-30 witnesses."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import argparse
import heapq
import io
import itertools
import json
import struct
import zstandard

from check_arrays import HERE, sha
from extension_action import D2, read

ROW=struct.Struct('>11I')
KEY=struct.Struct('>14I')


def entries(archive,record):
    previous=None
    count=record['footer']['distinct_projective_orbits']
    digest=sha256()
    with archive.open('rb') as source,zstandard.ZstdDecompressor().stream_reader(source) as raw,io.BufferedReader(raw) as lines:
        for i,line in enumerate(lines):
            digest.update(line)
            item=json.loads(line)
            if i<count:
                assert item['kind']=='projective_orbit'
                key=KEY.pack(*item['key'])
                assert previous is None or previous<key
                previous=key
                yield key,ROW.pack(*item['logical_rows'])
            else:
                assert i==count and item==record['footer']
        assert i==count and digest.hexdigest()==record['output_sha256']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('pilots',nargs='+',type=Path)
    parser.add_argument('--buckets',type=int,default=16)
    args=parser.parse_args()
    assert __debug__ and 0<args.buckets<=256
    prior=D2/'results/restriction10-physical30-pilot-parents'
    oldmeta=read(prior/'sample.json')
    before=prior/'parents-u32be.bin';assert sha(before)==oldmeta['parents_sha256']
    with before.open('rb') as f:
        old=set(iter(lambda:f.read(44),b''))
    assert len(old)==oldmeta['parents']
    args.output.mkdir()
    streams=[]; sources={}; samples=[];expected=0
    for pilot in args.pilots:
        summary,=pilot.glob('pilot-result-*.json');receipt=read(summary)
        assert receipt['coverage']=='selected_parent_ranges_only' and receipt['domain']['check_rows']==[(1<<30)-1]
        assert (receipt['domain']['n'],receipt['domain']['k'])==(30,11)
        for rec in receipt['ranges']:
            tag=f"{rec['start']:09}-{rec['count']:05}"
            archive=pilot/'q11-parts'/(tag+'.jsonl.zst')
            native=archive.with_name(tag+'.receipt.json')
            assert sha(archive)==rec['compressed_sha256'] and sha(native)==rec['receipt_sha256']
            assert read(native)['output_sha256']==rec['output_sha256']
            sources[str(archive.resolve().relative_to(D2))]=dict(compressed_sha256=sha(archive),
                native_sha256=sha(native),native_output_sha256=rec['output_sha256'],pilot_sha256=sha(summary))
            streams.append(entries(archive,rec));expected+=rec['footer']['distinct_projective_orbits']
    count=total=covered=0
    recovered=set()
    with ExitStack() as stack:
        handles=[]
        for j in range(args.buckets):
            path=args.output/f'bucket-{j:02d}'
            path.mkdir()
            samples.append(path)
            handles.append(stack.enter_context((path/'parents-u32be.bin').open('wb')))
        for key,group in itertools.groupby(heapq.merge(*streams),key=lambda item:item[0]):
            matrices=[v for _,v in group]
            total+=len(matrices)
            old_rows=old.intersection(matrices)
            if old_rows:
                recovered.update(old_rows);covered+=1
                continue
            bucket=int.from_bytes(sha256(key).digest()[:4],'little')%args.buckets
            handles[bucket].write(min(matrices));count+=1
    assert recovered==old and covered==len(old) and total==expected
    receipt=dict(status='PASS',native_occurrences=total,distinct_new_parents=count,
        prior_parents_excluded=covered,sources=sources,old_sample_sha256=sha(prior/'sample.json'),
        source_sha256=sha(Path(__file__)),buckets={})
    for path in samples:
        file=path/'parents-u32be.bin'
        sample=dict(status='PASS',scope='Disjoint additional physical eleven-row parents from verified length-30 pilot ranges.',
            n=30,k=11,parents=file.stat().st_size//44,parents_sha256=sha(file),producer_sha256=receipt['source_sha256'])
        dest=path/'sample.json';dest.write_text(json.dumps(sample,indent=2)+'\n')
        receipt['buckets'][path.name]=dict(parents=sample['parents'],receipt_sha256=sha(dest))
    assert sum(s['parents'] for s in receipt['buckets'].values())==count
    (args.output/'audit.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(total,covered,count,flush=True)


if __name__=='__main__':
    main()
