"""Certify physical moment supports and exhaust the radical-free nine-dimensional output universe."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations_with_replacement
import json
from math import comb, prod
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path[:0] = [str(D2/'verification/intrinsic_normalization'),str(D2/'verification/alternating_mass'),
                str(D2/'verification'),str(D2.parent/'research/verification')]
from independent_audit import image, intrinsic, rank, sha, tensor
from independent_physical import physical_words
from schreier import order
from audit_cutoff import verify_matrix
from width import schedule

SOURCE_SHA = 'ba8abb9369a2e465ac7f288a4bc1218a6096fe0a4d7e6e43aa88101ccd1e0e94'


def read(path):
    return json.loads(path.read_bytes())


def physical_rows(points):
    return [sum(((p>>i)&1)<<j for j,p in enumerate(points)) for i in range(9)]


def parse_supports(path):
    assert sha(path)==SOURCE_SHA
    section=path.read_text().split('def supports :')[0]
    entries=re.findall(r'\(\s*(\d+),\s*\[([0-9, ]*)\]\)',section)
    best={};inputs={};dimensions={}
    for index,values in entries:
        tag=int(index)
        points=[int(x) for x in values.split(',')]
        assert len(points)==len(set(points)) and all(0<=x<512 for x in points) and len(points)%2==0
        rows=physical_rows(points)
        assert all((x&y).bit_count()%2==0 for x,y in combinations_with_replacement(rows,2))
        words=physical_words(rows)
        assert inputs.setdefault(tag,words)==words
        dimensions[tag]=intrinsic(tensor(9,words))
        if tag not in best or len(best[tag])>len(points):
            best[tag]=points
    assert set(best)==set(range(1,349))
    return best,inputs,dimensions


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists() and args.workers>0
    source=HERE/'source/CertificateData.lean'
    best,coefficients,dimensions=parse_supports(source)
    base_path=D2/'verification/alternating_mass/audit-through9.json'
    order_path=base_path.with_name('independent-group-orders-through9.json')
    extra_path=base_path.with_name('discovery9-three-audit.json')
    base,group_check,extra=map(read,[base_path,order_path,extra_path])
    assert base['status']==extra['status']==group_check['status']=='PASS'
    assert group_check['mass_audit_sha256']==sha(base_path) and group_check['exact_graph_orders_independently_recomputed']
    old={v['output_id']:v['orbit_mass'] for v in base['records'] if v['q']==9}
    assert len(old)==280
    for item in extra['records']:
        name=item['protocol']['output_id']
        assert name not in old
        old[name]=item['orbit_mass']
    native=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    graph=D2/'verification/alternating_mass/groups'
    for binary,build in [(native,native.with_suffix('.build.json')),(graph,graph.with_name('build.json'))]:
        assert sha(binary)==read(build)['binary_sha256']
    evidence=[source,Path(__file__),base_path,order_path,extra_path,native,native.with_suffix('.build.json'),
              graph,graph.with_name('build.json'),D2/'verification/alternating_mass/schreier.py']
    group_size=prod(512-2**i for i in range(9))
    def identify(tag):
        points=best[tag];n=len(points);rows=physical_rows(points);words=coefficients[tag]
        result=json.loads(subprocess.check_output([str(native),'--witness','9',*map(str,rows)],text=True,timeout=120))
        canonical=result['output_words']
        assert result['intrinsic_k']==9 and result['canonicalization']=='pairing-product-graph-v1'
        assert image(9,words,result['witness']['basis_in_logical_rows'])==canonical
        oid='GQ9_'+''.join(f'{v:016x}' for v in canonical)
        raw=dict(n=n,k=9,r=1,intrinsic_k=9,logical_rows=rows,check_rows=[(1<<n)-1],d_Z=2,
                 error_coefficient=comb(n,2),N=10,w=10,output_id=oid,output_words=canonical,canonicalization=result['canonicalization'])
        matrix=[format(x,f'0{n}b')[::-1] for x in rows+raw['check_rows']]
        raw.update(generator_matrix_rows=matrix,schedule=schedule(matrix,9,list(range(1,n+1))))
        verify_matrix(raw)
        record=dict(catalog_entry=tag,protocol=raw,cubic_words=words,legacy_basis=result['witness']['basis_in_logical_rows'])
        if oid in old:
            mass=old[oid]
        else:
            payload=' '.join(map(str,[9,*words]))+'\n'
            group=json.loads(subprocess.check_output([str(graph)],input=payload,text=True,timeout=180))
            assert image(9,words,group['basis'])==group['words']
            for generator in group['generators']:
                assert image(9,words,generator)==words
            independent=order(group['generators'],9)
            assert independent['order']==group['group_order'] and group_size%group['group_order']==0
            mass=group_size//group['group_order']
            record.update(independent_group_order=independent,faithful_graph=group)
        return dict(record,orbit_mass=mass)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows=list(pool.map(identify,(tag for tag in sorted(best) if dimensions[tag]==9)))
    by_id={r['protocol']['output_id']:r for r in rows}
    assert len(rows)==len(by_id) and old.keys()<=by_id.keys()
    lower=base['levels'][-1]['represented_forms']-base['nondegenerate_form_masses']['9']
    total=lower+sum(r['orbit_mass'] for r in rows)
    assert total==1<<comb(9,3)
    previous=read(D2/'results/frontier-through28-with-unit12.json')
    projected={r['output_id']:r for r in previous['protocols'] if r['intrinsic_k']==9 and r['N']==r['w']==10 and r['output_id'] in by_id}
    assert old.keys()<=projected.keys()
    uncovered=[];improvements=[]
    for row in rows:
        p=row['protocol'];oid=p['output_id'];prev=projected.get(oid)
        if p['n']<=27:assert prev and prev['n']<=p['n']
        if (prev is None or prev['n']>28) and p['n']>28:uncovered.append(row['catalog_entry'])
        if prev is None and p['n']==28:improvements.append(row['catalog_entry'])
    doc=dict(schema='d2-nine-dimensional-alternating-universe-v1',status='PASS',intrinsic_dimension=9,
             radical_free_classes=len(rows),lower_dimensional_mass=lower,represented_forms=total,
             exact_orbit_mass_saturation=True,minimum_certified_input_ceiling_by_catalog=Counter(r['protocol']['n'] for r in rows),
             through28_catalog_additions=improvements,through28_classes_needing_physical_test=uncovered,
             prior_frontier_sha256=sha(D2/'results/frontier-through28-with-unit12.json'),source_commit='3c18a81cda4867849f7e183a3f9a52b51d082cde',
             source_files={str(p.relative_to(D2)):sha(p) for p in evidence},records=rows)
    args.output.write_text(json.dumps(doc,separators=(',',':'))+'\n')
    print(len(rows),total,improvements,uncovered,flush=True)


if __name__=='__main__':
    main()
