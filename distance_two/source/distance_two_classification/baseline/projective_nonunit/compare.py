"""Compare projective censuses and all physical marked flag orbits at every level."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/marked_layers'))
from compare_raw_levels import signature

def sha(data):
    return hashlib.sha256(data).hexdigest()

def split(data,tag):
    rows=defaultdict(list);counts={}
    for line in data.splitlines():
        record=json.loads(line);k=record['k']
        assert k not in counts
        if record['kind']=='raw_candidate':
            rows[k].append(record)
        else:
            assert record['kind']==tag and record['nonzero_representatives']==len(rows[k])
            assert sum(c['orbit_size'] for c in rows[k])==record['weighted_nonzero']
            counts[k]=record
    assert list(counts)==list(range(1,max(counts)+1))
    return rows,counts

def compare(before,after,worker):
    a,old=split(before,'census');b,new=split(after,'projective_census')
    assert old.keys()==new.keys()
    fields=('n','r','k','quotient_dimension','weighted_projective','weighted_nonzero',
            'projective_representatives','nonzero_representatives')
    evidence={}
    for k,v in old.items():
        assert all(v[f]==new[k][f] for f in fields),(k,v,new[k])
        assert v['representatives']>=new[k]['visited_representatives']
        assert v['weighted_subspaces']>=new[k]['weighted_visited_subspaces']
        assert signature(a[k],worker)==signature(b[k],worker)
        evidence[k]=dict(all_orbits=v['representatives'],visited=new[k]['visited_representatives'],
                         projective=v['projective_representatives'],nonzero=len(a[k]),weight=v['weighted_nonzero'])
    return dict(original_sha256=sha(before),pruned_sha256=sha(after),levels=evidence)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path)
    p.add_argument('--files',nargs=2,type=Path);p.add_argument('--maximum-length',type=int,default=20)
    a=p.parse_args()
    assert __debug__ and not a.output.exists()
    flag=D2/'baseline/marked_layers/production-build-reviewed/marked-flag-key'
    plain=D2/'baseline/length30_31/build-local/raw-worker-length31'
    fast=HERE/'build-local/raw-nonunit'
    results={}
    if a.files:
        results['paired_input']=compare(a.files[0].read_bytes(),a.files[1].read_bytes(),flag)
    else:
        domains=[json.loads((D2/'baseline'/f).read_bytes()) for f in ('check-spaces-through16.json','tasks18-20.json')]
        for domain in domains:
            for h in domain['check_spaces']:
                n=h['n'];checks=h['check_rows']
                if not 2<=len(checks)<=4 or n>a.maximum_length:
                    continue
                maximum=n//2-len(checks)
                if maximum<=0:
                    continue
                args=[str(n),str(maximum),*map(str,checks)]
                data=[subprocess.check_output([str(exe),*args],timeout=240) for exe in (plain,fast)]
                results[h.get('id',str([n,*checks]))]=compare(*data,flag)
    assert results
    doc=dict(status='PASS',inputs=len(results),candidate_levels=sum(len(v['levels']) for v in results.values()),
             flags=sum(l['nonzero'] for v in results.values() for l in v['levels'].values()),
             flag_checker_sha256=sha(flag.read_bytes()),comparator_sha256=sha(Path(__file__).read_bytes()),comparisons=results)
    a.output.write_text(json.dumps(doc,indent=2)+'\n')
    print(doc['inputs'],doc['candidate_levels'],doc['flags'],flush=True)

if __name__=='__main__':main()
