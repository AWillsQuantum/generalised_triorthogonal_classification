"""Certify the complete frontier for nonzero-diagonal outputs through 31 inputs."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

from partial_nonalternating import D2, read, sha
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import terms


def diagonal(row):
    rows=row.get('logical_rows')
    if rows is None:rows=[int(s[::-1],2) for s in row['generator_matrix_rows'][:row['k']]]
    return any(v.bit_count()%2 for v in rows)


def named_diagonal(row):
    return any(a==b==c and row['output_words'][j//64]>>(j%64)&1 for j,(a,b,c) in enumerate(terms(row['intrinsic_k'])))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path)
    args=parser.parse_args();assert __debug__ and not args.output.exists()
    evidence={}
    def bind(p):
        evidence[str(p.resolve().relative_to(D2))]=sha(p);return evidence[str(p.resolve().relative_to(D2))]
    source=D2/'results/frontier-through29.json';cert=D2/'results/through29-certification.json'
    assert read(cert)['complete_within_scope'] and read(cert)['evidence']['results/frontier-through29.json']==bind(source)
    bind(cert);all_prior=read(source)['protocols']
    prior=[r for r in all_prior if diagonal(r)]
    assert all(r['r']>=3 and named_diagonal(r) for r in prior)
    partial=D2/'results/partial-nonalternating30-r3-8-r2k6.json.gz'
    comparison=json.loads(gzip.decompress(partial.read_bytes()));bind(partial)
    assert comparison['status']=='PASS' and comparison['n']==30 and comparison['exact_distance']==2
    for path,h in comparison['evidence'].items():assert sha(D2/path)==h
    domain=D2/'results/n30-ranks3-through8-coverage.json';d=read(domain)
    assert comparison['evidence'][str(domain.relative_to(D2))]==bind(domain)
    assert d['status']=='PASS' and d['complete_within_stated_scope'] and d['scope']['retained_tasks']==7256
    seen=defaultdict(set);observed=0
    for r in prior:seen[r['output_id']].add((r['n'],r['N'],r['w']))
    short=D2/'results/n30-high-alternating-dominance.json'
    assert bind(short)==d['evidence'][str(short.relative_to(D2))]
    for idx,item in d['task_coverage'].items():
        if item['kind']=='constructive_strict_pareto_dominance':
            assert item['sha256']==sha(short)
            continue
        path=D2/item['receipt'];assert sha(path)==item['sha256']
        result=read(path);task=result['task'];assert task['n']==30 and task['r']>=3 and task['index']==int(idx)
        for r in result['candidates']:
            odd=diagonal(r);assert odd==named_diagonal(r)
            if odd:
                observed+=1;seen[r['output_id']].add((30,r['N'],r['w']))
    optimal=set()
    for oid,options in seen.items():
        for v in options:
            if not any(u!=v and all(x<=y for x,y in zip(u,v)) for u in options):
                optimal.add((oid,*v))
    thirty=[r.copy() for r in comparison['protocols'] if diagonal(r)]
    for r in thirty:
        assert r['r']>=3 and named_diagonal(r)
        r['unconditional_pareto_triple']=True
    rows=sorted([*prior,*thirty],key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    assert len(rows)==len(optimal) and optimal=={(r['output_id'],r['n'],r['N'],r['w']) for r in rows}
    odd=D2/'verification/odd_shortening/odd-frontier-dominance.json';o=read(odd);bind(odd)
    assert o['status']=='PASS' and o['levels']['31']['new_cumulative_pareto_triples']==0
    interval=D2/'verification/length30_31/interval31-audit.json';bind(interval);assert read(interval)['status']=='PASS'
    prior_ids={r['output_id'] for r in prior}
    proof=dict(status='PASS',complete_within_scope=True,maximum_input_length=31,exact_distance=2,
               scope='All nonzero output tensors T with x -> T(x,x,x) nonzero, up to CNOT and S.',
               rank_exclusion='At full support with two check rows a,b the all-ones row equals a+b+ab coordinatewise. Taking its dot product with any logical row gives zero by the mixed moments T(a,a,x), T(b,b,x), T(a,b,x). With one check the all-ones row is itself a check, and the same parity vanishes. A nonzero diagonal therefore requires at least three checks.',
               length30_physical_odd_candidates=observed,earlier_triples=len(prior),new_n30_pareto_triples=len(thirty),
               classes_of_exact_minimum_input_30=len(set(seen)-prior_ids),pareto_triples=len(optimal),output_classes=len(seen),
               length31_new_pareto_triples=0,source_sha256=sha(Path(__file__)),evidence=evidence,protocols=rows)
    args.output.mkdir(parents=True)
    path=args.output/'frontier.json.gz';path.write_bytes(gzip.compress(json.dumps(proof,separators=(',',':')).encode(),mtime=0))
    table=args.output/'table.csv'
    with table.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['output_id','intrinsic_k','n','N','w','d_Z'],extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)
    summary={k:v for k,v in proof.items() if k!='protocols'}
    summary.update(frontier_sha256=sha(path),table_sha256=sha(table))
    (args.output/'certificate.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(len(rows),len(seen),len(thirty),len(set(seen)-prior_ids),flush=True)


if __name__=='__main__':main()
