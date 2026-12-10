"""Isolated length30/31 bounds, old-output, new-domain and hybrid-basis checks."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
BASE=D2/'baseline'
NEW=BASE/'length30_31'
RAW=NEW/'build-local/raw-worker-length31'
TENSOR=NEW/'build-local/tensor-worker-length31'
OLDRAW=BASE/'marked_layer_n29/build/raw-worker-layers-n29'
OLDTENSOR=BASE/'marked_layers/production-build-reviewed/tensor-worker-q13'
sys.path.insert(0,str(BASE))
from run import check_matrix,exact_distance_and_coefficient
spec=importlib.util.spec_from_file_location('independent_spanning',D2/'verification/spanning_tensor_independent/audit.py')
independent=importlib.util.module_from_spec(spec);spec.loader.exec_module(independent)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(binary,args,seconds=60):
    p=subprocess.run([str(binary.resolve()),*map(str,args)],text=True,capture_output=True,timeout=seconds)
    if p.returncode:raise RuntimeError(p.stderr)
    return p.stdout


def tensor(rows,witness=False):
    return json.loads(run(TENSOR,(['--witness'] if witness else [])+[len(rows),*rows]))


def replay(rows,result):
    independent.verify(rows,dict(grouped=True,q=result['intrinsic_k'],
        key=result['output_words'],basis_in_logical_rows=result['witness']['basis_in_logical_rows']))


def main():
    started=time.monotonic();report={}
    assert (NEW/'marked_code_canonical.cpp').read_bytes()==(BASE/'marked_layer_n29/marked_code_canonical.cpp').read_bytes()
    assert (NEW/'marked_code_canonical.hpp').read_bytes()==(BASE/'marked_layer_n29/marked_code_canonical.hpp').read_bytes()
    assert (NEW/'tensor_graph_legacy.hpp').read_bytes()==(BASE/'tensor_graph_prefix.hpp').read_bytes()
    assert (NEW/'tensor_line_graph.hpp').read_bytes()==(BASE/'tensor_line_graph_prefix.hpp').read_bytes()
    # The staged low-length task domain provides 86 required callback levels and
    # 20 projective nonzero physical representatives, including radicals.
    low=json.loads((BASE/'staged-regression-domain.json').read_text())
    groups={}
    for t in low['tasks']:groups.setdefault(t['check_space_id'],[]).append(t)
    raw_levels=0;old_keys=0
    for group in groups.values():
        t=group[0];maximum=max(x['k'] for x in group);args=[t['n'],maximum,*t['check_rows']]
        original=run(OLDRAW,args);current=run(RAW,args)
        assert original==current
        for line in current.splitlines():
            row=json.loads(line)
            if row['kind']=='census':raw_levels+=1;continue
            out=tensor(row['logical_rows'],True);replay(row['logical_rows'],out)
            expected=json.loads(run(OLDTENSOR,[row['k'],*row['logical_rows']]))
            assert {k:out[k] for k in expected}==expected
            old_keys+=1
    assert raw_levels==86 and old_keys==20,(raw_levels,old_keys)
    report['unchanged_low_scope']=dict(callback_levels=raw_levels,raw_candidate_records=old_keys,byte_identical_raw=True,old_tensor_results_exact=True)
    domains={}
    for n in [30,31]:
        path=D2/f'data/tasks{n}.json';d=json.loads(path.read_text());tasks=d['tasks'];checks=d['check_spaces']
        assert all(1<=t['k']<=14 and t['k']+t['r']<=n//2 for t in tasks)
        assert all(1<=c['r']<=15 and len(c['check_rows'])==c['r'] and all(0<h<1<<n for h in c['check_rows']) for c in checks)
        minimum_r=min(c['r'] for c in checks)
        domains[n]=dict(sha256=sha(path),checks=len(checks),tasks=len(tasks),minimum_r=minimum_r,
            maximum_r=max(c['r'] for c in checks),maximum_k=max(t['k'] for t in tasks),
            maximum_N=max(t['r']+t['k'] for t in tasks),quotient_dimension_bound=n-2*minimum_r)
    assert domains[30]['maximum_k']==14 and domains[31]['maximum_k']==11
    report['domains']=domains
    # Choose real nonunit length31 check spaces across several quotient sizes.
    d=json.loads((D2/'data/tasks31.json').read_text())
    pruning=json.loads((D2/'analysis/logical-pruning31.json').read_text())
    survivors={}
    for i in pruning['survivor_task_indices']:
        t=d['tasks'][i];a=pruning['check_analysis'][t['check_space_id']]
        if a['quotient_dimension']<=7:survivors.setdefault(t['check_space_id'],[]).append(t)
    chosen={}
    for key,group in sorted(survivors.items()):
        qdim=pruning['check_analysis'][key]['quotient_dimension']
        chosen.setdefault(qdim,group)
    pilots=[];candidates=0
    for qdim,group in sorted(chosen.items()):
        t=group[0];maximum=max(x['k'] for x in group)
        output=run(RAW,[31,maximum,*t['check_rows']])
        (HERE/f'n31-qdim{qdim}.jsonl').write_text(output)
        rows=[json.loads(line) for line in output.splitlines()];count=0
        for raw in rows:
            if raw['kind']!='raw_candidate':continue
            physical=[format(x,'031b')[::-1] for x in raw['logical_rows']+raw['check_rows']]
            _,columns=check_matrix(physical,raw['k'])
            assert exact_distance_and_coefficient(columns,raw['k'])==(2,raw['error_coefficient'])
            out=tensor(raw['logical_rows'],True);replay(raw['logical_rows'],out)
            old=json.loads(run(OLDTENSOR,[raw['k'],*raw['logical_rows']]))
            assert {k:out[k] for k in old}==old
            count+=1
        candidates+=count;pilots.append(dict(check_space_id=t['check_space_id'],quotient_dimension=qdim,levels=maximum,candidates=count))
    assert candidates>0
    report['n31_real_pilots']=pilots
    # Only small graphs are constructed locally at q14. The separately
    # completed Engaging line benchmark binds the two actual fixture bases.
    fixture_path=D2/'verification/canonical_scaling/q14/fixture30.json'
    f=json.loads(fixture_path.read_text());rng=random.Random(310014)
    samples=[f['logical_rows'],f['basis_changed_and_permuted_rows']]
    for _ in range(30):
        rows=list(f['logical_rows'])
        for step in range(140):
            a,b=rng.sample(range(14),2);rows[a]^=rows[b]
        samples.append(rows)
    outputs=[]
    for rows in samples:
        out=tensor(rows,True);replay(rows,out)
        assert out['canonicalization']=='invariant-spanning-or-line-graph-v1'
        assert out['witness']['branch']=='invariant-spanning' and out['witness']['graph_vertices']==1305
        outputs.append(out)
    assert all(x['output_words']==outputs[0]['output_words'] for x in outputs)
    benchmark=D2/'verification/canonical_scaling/q14/engaging-32349903/benchmark.json'
    legacy=json.loads(benchmark.read_text());assert legacy['status']=='PASS' and legacy['q']==14
    report['q14']=dict(cases=len(samples),explicit_full_tensor_replay=True,bases_invariant=True,
        scheme=outputs[0]['canonicalization'],small_key=outputs[0]['output_words'],primal=45,graph_vertices=1305,
        legacy_line_key=legacy['key'],legacy_line_benchmark_sha256=sha(benchmark),
        note='Different explicitly named q14 schemes; no existing output ID migrated.')
    # Input rejection guards prevent physical bits outside n and unsafe caps.
    rejected=0
    for args in [[32,1,(1<<32)-1],[30,15,(1<<30)-1],[30,1,1<<30],[8,4,255]]:
        p=subprocess.run([str(RAW.resolve()),*map(str,args)],capture_output=True,text=True)
        assert p.returncode and not p.stdout;rejected+=1
    report.update(status='PASS',rejected_out_of_scope_inputs=rejected,
                  elapsed_seconds=time.monotonic()-started,
                  source_manifest_sha256=sha(NEW/'production-source-manifest.json'),
                  binaries={str(p):sha(p) for p in [RAW,TENSOR]},auditor_sha256=sha(Path(__file__)))
    (HERE/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':main()
