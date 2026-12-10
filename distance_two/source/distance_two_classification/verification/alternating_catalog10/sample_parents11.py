"""Select n=30 projective parent flags from verified pilot shards for a restriction benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import zstandard

from check_arrays import HERE, sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pilot',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--per-range',type=int,required=True)
    args=p.parse_args();assert __debug__ and args.per_range>0 and not args.output.exists()
    summary,=args.pilot.glob('pilot-result-*.json')
    report=json.loads(summary.read_bytes())
    assert report['coverage']=='selected_parent_ranges_only'
    domain=report['domain'];assert (domain['n'],domain['k'],domain['check_rows'])==(30,11,[(1<<30)-1])
    selected={};sources={}
    for entry in report['ranges']:
        tag=f"{entry['start']:09}-{entry['count']:05}"
        root=args.pilot/'q11-parts';packed=root/(tag+'.jsonl.zst');receipt=root/(tag+'.receipt.json')
        assert sha(packed)==entry['compressed_sha256'] and sha(receipt)==entry['receipt_sha256']
        assert json.loads(receipt.read_bytes())['output_sha256']==entry['output_sha256']
        count=entry['footer']['distinct_projective_orbits']
        chosen=set(random.Random(734010+entry['start']).sample(range(count),min(args.per_range,count)))
        raw=hashlib.sha256();actual=0
        with packed.open('rb') as f,zstandard.ZstdDecompressor().stream_reader(f) as z:
            import io
            with io.BufferedReader(z) as lines:
                for i,line in enumerate(lines):
                    raw.update(line)
                    if i in chosen:
                        rec=json.loads(line);assert rec['kind']=='projective_orbit' and len(rec['logical_rows'])==11
                        key=tuple(rec['key']);selected.setdefault(key,rec['logical_rows']);actual+=1
                    if i==count:assert json.loads(line)==entry['footer']
        assert i==count and raw.hexdigest()==entry['output_sha256'] and actual==len(chosen)
        sources[tag]=dict(archive_sha256=sha(packed),raw_sha256=raw.hexdigest(),sampled=actual,total=count)
    args.output.mkdir();path=args.output/'parents-u32be.bin'
    keys=sorted(selected)
    random.Random(734010).shuffle(keys)
    with path.open('wb') as out:
        for key in keys:out.write(struct.pack('>11I',*selected[key]))
    doc=dict(status='PASS',scope='A fixed sample of complete projective physical flags, for positive witnesses and throughput measurement.',
             n=30,k=11,parents=len(keys),parents_sha256=sha(path),sources=sources,
             raw_pilot_sha256=sha(summary),source_sha256=sha(Path(__file__)))
    (args.output/'sample.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(len(keys),flush=True)


if __name__=='__main__':main()
