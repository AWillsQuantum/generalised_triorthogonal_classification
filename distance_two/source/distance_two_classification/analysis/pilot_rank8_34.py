"""Measure selected length-34 rank-eight extensions with exact parent and output bindings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess


def sha(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('level','native','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--workers',type=int,default=8)
    a=parser.parse_args()
    assert __debug__ and not a.output.exists() and a.workers>0
    import gmpy2
    libdir=Path(gmpy2.__file__).resolve().parents[1]/'gmpy2.libs'
    assert libdir.is_dir()
    native_env=dict(os.environ,LD_LIBRARY_PATH=os.pathsep.join([str(libdir),os.environ.get('LD_LIBRARY_PATH','')]))
    census=json.loads((a.level/'census.json').read_bytes())
    assert (census['n'],census['r'],census['classes'],census['ranges'])==(34,7,12305313,5997)
    assert sha(a.native)=='37ee7b3b323ae27309fb0f6f0a9cdf02c5e9071db673cb2764805e97dc6e1d0d'
    receipts=sorted(a.level.glob('*.receipt.json'));assert len(receipts)==census['ranges']
    rng=random.Random(3408);examples=set();inputs={}
    for p in sorted(rng.sample(receipts,32)):
        rec=json.loads(p.read_bytes());file=p.with_name(p.name.replace('.receipt.json','.jsonl'))
        assert sha(file)==rec['output_sha256'] and rec['input_sha256']==census['parent_sha256']
        count=rec['summary']['children'];subset=set(rng.sample(range(count),min(count,32)))
        with file.open() as stream:
            for i,line in enumerate(stream):
                if i in subset:
                    row=json.loads(line);assert row['kind']=='child' and len(row['check_rows'])==7
                    examples.add(tuple(row['check_rows']))
        assert i==count
        inputs[p.name]={'receipt_sha256':sha(p),'source_sha256':rec['output_sha256'],'sampled_ordinals':sorted(subset)}
    codes=sorted(examples);assert 256<=len(codes)<=1024
    a.output.mkdir(parents=True)
    parents=a.output/'parents.txt'
    parents.write_text(f'D2CHECK1 34 8 1 7 {len(codes)}\n'+''.join(' '.join(map(str,v))+'\n' for v in codes))
    def run(start):
        n=min(8,len(codes)-start);dest=a.output/f'part-{start:04}.jsonl'
        with dest.open('x') as raw:
            subprocess.run([str(a.native),str(parents),str(start),str(n)],check=True,stdout=raw,timeout=900,env=native_env)
        children=0;total=None
        with dest.open() as stream:
            for line in stream:
                record=json.loads(line)
                if record['kind']=='child':
                    assert total is None and len(record['check_rows'])==8;children+=1
                else:
                    assert total is None and record['kind']=='range_complete';total=record
        assert total and (total['start'],total['count'],total['children'])==(start,n,children)
        return dict(start=start,count=n,bytes=dest.stat().st_size,sha256=sha(dest),summary=total)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        outputs=list(pool.map(run,range(0,len(codes),8)))
    report=dict(status='PASS',n=34,check_rank=8,parents=len(codes),range_outputs=outputs,
                parent_file_sha256=sha(parents),parent_census_sha256=sha(a.level/'census.json'),
                input_receipts=inputs,source_sha256=sha(Path(__file__)),native_sha256=sha(a.native),
                total_output_bytes=sum(v['bytes'] for v in outputs),
                total_cpu_seconds=sum(v['summary']['cpu_seconds'] for v in outputs),
                scope='Feasibility sample of stored rank-seven shard occurrences. Different multiplicities in those shards preclude treating the sample as uniform over distinct parent orbits.')
    (a.output/'pilot.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(codes),report['total_cpu_seconds'],report['total_output_bytes'],flush=True)


if __name__=='__main__':
    main()
