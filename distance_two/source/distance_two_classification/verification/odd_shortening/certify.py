"""Certify strict earlier dominance of every isolated Pareto row at lengths 29,31,33."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import subprocess

from project import D2,HERE,SOURCES,CERTS,read,sha,verify_matrix,terms

spec=importlib.util.spec_from_file_location('physical_basis',D2/'baseline/projective_processing/verify.py')
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)


def cost(r):return (r['n'],r['N'],r['w'])


def rows(r):return [int(s[::-1],2) for s in r['generator_matrix_rows']][:r['k']]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--workers',type=int,default=3)
    a=p.parse_args();assert __debug__ and not a.output.exists() and a.workers>0
    early=defaultdict(list);evidence={}
    def bind(path):
        v=sha(path);evidence[str(path.relative_to(D2))]=v;return v
    def add(r):
        c=cost(r);vs=early[r['output_id']]
        if any(all(x<=y for x,y in zip(cost(s),c)) for s in vs):return
        vs[:]=[s for s in vs if not all(x<=y for x,y in zip(c,cost(s)))];vs.append(r)
    known=D2/'results/frontier-through28-projective-partial.json';bind(known)
    for row in read(known)['protocols']:add(row)
    lane=D2/'results/laptop/projective30-engaging-bridge'
    pub=lane/'publication-d8b250ecd4485114.json';bind(pub);manifest=read(pub)
    assert manifest['status']=='PASS'
    for i,item in manifest['receipts'].items():
        if not item['candidates']:continue
        fp=lane/f'bridge-task-{int(i):08}.json'
        assert sha(fp)==item['sha256'];matrices=read(fp)['candidates'];assert len(matrices)==item['candidates']
        for row in matrices:add(row)
    odd={};answer={};extra=[]
    for n in SOURCES:
        frontier=D2/SOURCES[n];audit=D2/CERTS[n];local=HERE/f'length{n}.json'
        audit_data=read(audit);bind(audit);front_sha=bind(frontier)
        if n==29:assert audit_data['complete'] and audit_data['evidence'][SOURCES[n]]==front_sha
        else:assert audit_data['status']=='PASS' and audit_data['frontier_sha256']==front_sha
        d=read(local);bind(local);bind(HERE/'project.py')
        assert d['status']=='PASS' and d['frontier_sha256']==front_sha and d['code_sha256']==sha(HERE/'project.py')
        odd[n]=read(frontier)['protocols']
        assert len(odd[n])==d['isolated_frontier_rows']
        answer[n]=dict(isolated_rows=len(odd[n]),directly_shortened=len(d['witnesses']),earlier_witness_lengths=Counter(),
                       projected_witness_file=str(local.relative_to(D2)),additional_witnesses={})
        unresolved=set(d['unresolved_frontier_indices'])
        assert unresolved==set(range(len(odd[n])))-set(map(int,d['witnesses']))
        for idx,w in d['witnesses'].items():
            i=int(idx);o=odd[n][i];r=w['earlier_protocol'];verify_matrix(r)
            assert o['output_id']==r['output_id'] and cost(r)[0]<n and r['N']<=o['N'] and r['w']<=o['w']
            assert o['k']==r['k'] and terms(rows(o))==terms(rows(r))
            answer[n]['earlier_witness_lengths'][r['n']]+=1;add(r)
        extra.extend((n,i) for i in sorted(unresolved))
    worker=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    build=worker.with_suffix('.build.json');assert bind(worker)==read(build)['binary_sha256'];bind(build)
    def native(r):
        logical=rows(r);result=json.loads(subprocess.check_output([str(worker),'--witness',str(r['k']),*map(str,logical)],text=True,timeout=600))
        assert r['intrinsic_k']==result['intrinsic_k'] and r['output_words']==result['output_words'] and r['canonicalization']==result['canonicalization']
        basis=result['witness']['basis_in_logical_rows']
        check.replay_basis(dict(logical_rows=logical,intrinsic_k=r['intrinsic_k']),basis,r['intrinsic_k'],r['output_words'])
        return basis
    def match(pair):
        n,i=pair;o=odd[n][i]
        # The input corpus or an independent puncture of another source may supply an earlier witness.
        e=min((r for r in early[o['output_id']] if r['n']<n and r['N']<=o['N'] and r['w']<=o['w']),key=cost)
        verify_matrix(o);verify_matrix(e)
        assert e['output_words']==o['output_words'] and e['intrinsic_k']==o['intrinsic_k']
        compact={k:e[k] for k in ('n','k','r','intrinsic_k','d_Z','N','w','output_id','output_words','canonicalization','error_coefficient','generator_matrix_rows','schedule')}
        return n,i,dict(earlier_protocol=compact,earlier_basis=native(e),original_basis=native(o))
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for n,i,record in pool.map(match,extra):
            answer[n]['additional_witnesses'][i]=record
            answer[n]['earlier_witness_lengths'][record['earlier_protocol']['n']]+=1
    for n,d in answer.items():
        assert d['directly_shortened']+len(d['additional_witnesses'])==len(odd[n])==sum(d['earlier_witness_lengths'].values())
        d['new_cumulative_pareto_triples']=0
    doc=dict(schema='d2-verified-odd-length-earlier-dominance-v1',status='PASS',exact_distance=2,levels=answer,evidence=evidence,
             physical_auditor_sha256=sha(D2/'verification/audit_cutoff.py'),basis_auditor_sha256=sha(D2/'baseline/projective_processing/verify.py'),
             source_sha256=sha(Path(__file__)))
    a.output.write_text(json.dumps(doc,separators=(',',':'))+'\n')
    print([(n,d['isolated_rows'],d['directly_shortened'],len(d['additional_witnesses'])) for n,d in answer.items()],flush=True)


if __name__=='__main__':main()
