"""Compare all selected rank-eight extension streams across the laptop and Engaging."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('pilot','native','output'):parser.add_argument(name,type=Path)
    a=parser.parse_args();assert __debug__ and not a.output.exists()
    p=a.pilot/'pilot.json';v=json.loads(p.read_bytes());parents=a.pilot/'parents.txt'
    assert v['status']=='PASS' and sha(parents)==v['parent_file_sha256'] and v['n']==34 and v['check_rank']==8
    assert sha(a.native) in json.loads(a.native.with_suffix('.build.json').read_bytes())['sha256'].values()
    cursor=0
    for item in v['range_outputs']:
        assert item['start']==cursor and item['count']>0
        cursor+=item['count']
    assert cursor==v['parents']
    def check(item):
        start=item['start'];p=a.pilot/f'part-{start:04}.jsonl';assert sha(p)==item['sha256']
        remote=p.read_bytes().splitlines()
        local=subprocess.check_output([str(a.native.resolve()),str(parents),str(start),str(item['count'])],timeout=900).splitlines()
        assert local[:-1]==remote[:-1] and len(local)-1==item['summary']['children']
        one=json.loads(local[-1]);two=json.loads(remote[-1]);assert item['summary']==two
        cpu=one.pop('cpu_seconds');two.pop('cpu_seconds');assert one==two
        return len(local)-1,cpu
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(check,v['range_outputs']))
    summary=dict(status='PASS',scope=v['scope'],parents=cursor,ranges=len(results),
                 identical_child_records=sum(x for x,y in results),local_cpu_seconds=sum(y for x,y in results),
                 native_sha256=sha(a.native),pilot_sha256=sha(p),source_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(summary,indent=2)+'\n')
    print(cursor,summary['identical_child_records'],flush=True)


if __name__=='__main__':main()
