"""Compare distributed/filter-free augmentation with full audited orbit enumeration."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from driver import export,ledger,materialize,merge,shard


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def signature(path):
    rows=ledger(path);header=next(rows)
    return header,{tuple(row['key']):(row['orbit_size'],row['automorphism_order'])for row in rows}


def census(path):
    records=[json.loads(line)for line in path.read_text().splitlines()]
    assert records[-1]['kind']=='census'
    return records[-1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--cases',default='8:2,8:3,10:3,12:4,16:6,18:8')
    p.add_argument('--seconds',type=int,default=300)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    report=[]
    for item in a.cases.split(','):
        n,q=map(int,item.split(':'));out=a.output/f'n{n}-q{q}';out.mkdir()
        checks=[(1<<n)-1]
        parent=out/'parent.jsonl';reference=out/'reference.jsonl'
        export(a.worker,n,q-1,checks,parent,a.seconds)
        export(a.worker,n,q,checks,reference,a.seconds)
        expected_header,expected=signature(reference)
        materialize(a.worker,reference,out/'reference-raw.jsonl',a.seconds)
        expected_census=census(out/'reference-raw.jsonl')
        count=next(ledger(parent))['orbit_count']
        bounds=sorted(set([0,count//3,2*count//3,count]))
        if count==0:bounds=[0,0]
        modes={}
        for filter_mode in ('on','off'):
            files=[];stats=[];started=time.monotonic()
            for i,(start,stop) in enumerate(zip(bounds,bounds[1:])):
                path=out/f'{filter_mode}-shard{i}.jsonl'
                result=shard(a.worker,parent,path,start,stop,filter_mode,a.seconds)
                stats.append(result['statistics']);files.append(path)
            merged=out/f'{filter_mode}-merged.jsonl';result=merge(parent,files,merged)
            actual_header,actual=signature(merged)
            assert actual_header==expected_header and actual==expected
            raw=out/f'{filter_mode}-raw.jsonl';materialize(a.worker,merged,raw,a.seconds)
            assert census(raw)==expected_census
            # A single-range run must choose exactly the same earliest origin
            # and physical representative as the distributed merge.
            single=out/f'{filter_mode}-single.jsonl'
            shard(a.worker,parent,single,0,count,filter_mode,a.seconds)
            single_merged=out/f'{filter_mode}-single-merged.jsonl'
            merge(parent,[single],single_merged)
            assert merged.read_bytes()==single_merged.read_bytes()
            modes[filter_mode]=dict(shards=len(files),elapsed_seconds=time.monotonic()-started,
                                   native_seconds=sum(s['elapsed_seconds']for s in stats),
                                   parent_seconds=sum(s['parent_seconds']for s in stats),
                                   filter_seconds=sum(s['filter_seconds']for s in stats),
                                   canonical_seconds=sum(s['canonical_seconds']for s in stats),
                                   extensions=sum(s['extensions']for s in stats),
                                   rejections=sum(s['rejections']for s in stats),
                                   global_duplicates=result['global_duplicate_children'])
        record=dict(n=n,q=q,parent_orbits=count,child_orbits=len(expected),
                    exact_orbit_sets_equal=True,full_censuses_equal=True,earliest_global_origins_equal=True,
                    census=expected_census,modes=modes,parent_sha256=digest(parent),reference_sha256=digest(reference))
        report.append(record)
        (a.output/'progress.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(record),flush=True)
    result=dict(status='PASS',worker_sha256=digest(a.worker),verifier_sha256=digest(Path(__file__)),
                driver_sha256=digest(Path(__file__).with_name('driver.py')),cases=report,
                production_sources_changed=False,cluster_jobs_launched=False)
    (a.output/'verification.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
