"""Replay every physical witness and independently prove all its peak-width minima."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import sys

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification'));from audit_through25 import pareto,semantic

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def row_digest(rows):
    h=hashlib.sha256()
    for row in rows:h.update(json.dumps(row,separators=(',',':'),sort_keys=True).encode()+b'\n')
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frontier',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    assert __debug__ and not a.output.exists() and a.workers>0
    d=json.loads(a.frontier.read_bytes());rows=d['protocols']
    assert d['maximum_input_length']==28 and d['exact_distance']==2 and len(rows)==d['pareto_triples']
    assert all(8<=r['n']<=28 and r['N']==r['k']+r['r'] and r['w']==r['schedule']['width'] for r in rows)
    assert len(rows)==len(pareto(rows)) and {semantic(r) for r in rows}==pareto(rows)
    source=HERE/'physical_schedule.cpp';exe=HERE/('physical-schedule-'+sha(source)[:16])
    subprocess.run(['c++','-std=c++20','-O3',str(source),'-o',str(exe)],check=True)
    with tempfile.TemporaryFile(mode='w+',dir=a.output.parent) as f:
        for r in rows:
            n,k=r['n'],r['k'];s=r['schedule'];strings=r['generator_matrix_rows'];ex=s['rows_in_execution_order']
            assert len(strings)==len(ex)==r['N'] and len(s['order_1based'])==len(s['live_rows'])==n
            assert all(len(x)==n and not set(x)-{'0','1'} for x in [*strings,*ex])
            raw=[int(x[::-1],2) for x in strings]
            if 'logical_rows' in r:assert r['logical_rows']+r['check_rows']==raw
            payload=[n,k,r['r'],r['d_Z'],r['error_coefficient'],r['intrinsic_k'],*raw,r['w'],*s['order_1based'],*s['live_rows'],*[int(x[::-1],2) for x in ex]]
            f.write(' '.join(map(str,payload))+'\n')
        f.seek(0);assert int(subprocess.check_output([str(exe)],stdin=f))==len(rows)
    solver=D2/'verification/width-forward'
    work=[r for r in rows if r['w']>r['k']+1]
    def no(r):
        s=subprocess.check_output([str(solver),'--outputs',str(r['k']),'--threshold',str(r['w']-1),'--max-states','5000000'],
               input='\n'.join(r['generator_matrix_rows'])+'\n',text=True,timeout=300)
        result=json.loads(s);assert result['status']=='NO' and result['threshold']==r['w']-1
        return dict(output_id=r['output_id'],n=r['n'],N=r['N'],w=r['w'],decision=result)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:decisions=list(pool.map(no,work))
    result=dict(schema='d2-physical-frontier-width-audit-v1',status='PASS',witnesses=len(rows),classes=d['output_classes'],
                optimal_by_final_cut=len(rows)-len(work),optimal_by_independent_forward=len(work),decisions=decisions,
                input_frontier_sha256=sha(a.frontier),protocol_list_sha256=row_digest(rows),physical_source_sha256=sha(source),
                physical_binary_sha256=sha(exe),forward_binary_sha256=sha(solver),auditor_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(len(rows),len(work),result['protocol_list_sha256'],flush=True)


if __name__=='__main__':main()
