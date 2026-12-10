"""Rebuild an indexed raw coverage certificate and replay every selected physical matrix."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/indexed_domain'))
from domain import Domain,sha


def read(path): return json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--require-complete-nonunit',action='store_true')
    args=p.parse_args()
    assert __debug__ and not args.output.exists()
    snap=args.snapshot.resolve()
    assert snap.name=='wide-'+sha(snap/'manifest.sha256')[:16]
    for line in (snap/'manifest.sha256').read_text().splitlines():
        h,name=line.split();assert sha(snap/name)==h
    plan=read(snap/'plan.json');n=plan['n']
    selection=D2/f'data/selected{n}-complete'
    selected=read(selection/'publication.json')
    seal=D2/'verification/indexed_domain/selected32-33-audit.json'
    assert sha(seal)==plan['selection_audit_sha256']=='25e3eb88a34836b86822fe5fc8bd992c8b19c5af099babb04072ea44be07def3'
    pinned=next(r for r in read(seal)['lengths'] if r['n']==n)
    assert sha(selection/'publication.json')==pinned['selection_publication_sha256']
    assert sha(selection/'groups.jsonl')==pinned['selection_groups_sha256']
    expected={p['task']['index']:p['task'] for line in (selection/'groups.jsonl').open()
              for p in json.loads(line)['task_packets'] if p['task']['r']>1}
    assert len(expected)==plan['nonunit_tasks']
    proof_review=HERE/'wide-independent-source-review.json';review=read(proof_review)
    assert review['status']=='PASS'
    for name,digest in review['sources'].items(): assert sha(D2/name)==digest
    native=D2/'baseline/projective_wide/build-local/raw-projective-wide'
    native_sha=sha(native);build_sha=sha(native.with_suffix('.build.json'))
    assert native_sha==read(snap/'controls-v1.json')['workers'][native.name] and native_sha==read(native.with_suffix('.build.json'))['binary_sha256']
    driver_sha=sha(snap/'capture.py');domain_sha=selected['scientific_domain_sha256']
    src=HERE/'check_physical.cpp'
    build_dir=HERE/'physical-build';build_dir.mkdir(exist_ok=True)
    exe=build_dir/('physical-'+sha(src)[:16])
    command=['c++','-std=c++20','-O2',str(src),'-o',str(exe)]
    if not exe.exists(): subprocess.run(command,check=True)
    compiler=subprocess.check_output(['c++','--version'],text=True).splitlines()[0]
    inventory={};seen=set();q_hist=Counter();weighted=0;checks=0
    with Domain(D2/f'data/tasks{n}-indexed',domain_sha,pinned['index_manifest_sha256']) as domain:
        with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as audit:
            for lane,v in plan['lanes'].items():
                path=snap/(lane+'.json');lane_sha=sha(path);spec=read(path)
                base=D2/'results'
                if v['site']!='laptop':base/= 'laptop'
                for g in spec['groups']:
                    h=g['check_space_id'];folder=base/(snap.name+'-'+lane)/h;proof=folder/'complete.json'
                    if not proof.exists():
                        assert not args.require_complete_nonunit,h
                        continue
                    cap=read(proof);inputs=cap['inputs'];ts=g['tasks']
                    assert cap['schema']=='d2-coincident-column-projective-levels-v1' and inputs['required_tasks']==ts
                    assert all(inputs[f]==ts[0][f] for f in ('check_space_id','n','check_rows')) and inputs['target_k']==max(t['k'] for t in ts)
                    assert inputs['binary_sha256']==native_sha and inputs['build_sha256']==build_sha and inputs['driver_sha256']==driver_sha
                    assert inputs['domain_sha256']==domain_sha==spec['domain_sha256'] and inputs['lane_sha256']==lane_sha
                    assert set(cap['levels'])=={f'q{k:02}.jsonl' for k in range(1,inputs['target_k']+1)}
                    checks+=1
                    for t in ts:
                        idx=t['index'];assert idx not in seen and domain.lookup(idx)==t==expected[idx];seen.add(idx)
                        data=folder/('q%02d.jsonl'%t['k']);blob=data.read_bytes()
                        assert hashlib.sha256(blob).hexdigest()==cap['levels'][data.name]
                        rows=[json.loads(line) for line in blob.splitlines()];c=rows.pop()
                        assert c['kind']=='projective_census' and c['mode']=='orbits'
                        assert all(c[f]==t[f] for f in ('n','r','k'))
                        assert 0<=len(rows)==c['nonzero_representatives']<=c['projective_representatives']<=c['visited_representatives']
                        mass=sum(row['orbit_size'] for row in rows)
                        assert 0<=mass==c['weighted_nonzero']<=c['weighted_projective']<=c['weighted_visited_subspaces']
                        weighted+=mass
                        for row in rows:
                            assert row['kind']=='raw_candidate' and row['orbit_size']>0 and all(row[f]==t[f] for f in ('n','r','k','check_rows'))
                            q_hist[row['intrinsic_k']]+=1
                            line=[n,t['k'],t['r'],row['d_Z'],row['error_coefficient'],row['intrinsic_k'],*row['logical_rows'],*row['check_rows']]
                            assert len(row['logical_rows'])==t['k']
                            audit.stdin.write(' '.join(map(str,line))+'\n')
                        inventory[idx]=[str(data.relative_to(D2)),cap['levels'][data.name],len(rows)]
            audit.stdin.close()
            count=int(audit.stdout.read());assert audit.wait()==0 and count==sum(q_hist.values())
    if args.require_complete_nonunit:assert seen==expected.keys()
    result=dict(schema='d2-wide-indexed-projective-physical-census-v1',status='PASS',n=n,checks=checks,
                nonunit_tasks=len(seen),required_nonunit=len(expected),all_retained=pinned['retained_tasks'],excluded=pinned['excluded_tasks'],
                complete_nonunit=(seen==expected.keys()),complete_raw_length=(seen==expected.keys() and not plan['unit_separate']),
                candidate_orbits=count,weighted_nonzero_sum_across_tasks=weighted,intrinsic_dimensions=q_hist,
                snapshot_sha256=sha(snap/'manifest.sha256'),review_sha256=sha(proof_review),selection_sha256=sha(seal),
                independent_physical_checker=dict(source=sha(src),binary=sha(exe),compiler=compiler,command=command),
                auditor_sha256=sha(Path(__file__)),tasks=inventory,final_output_and_width_certification=False)
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(checks,len(seen),count,result['complete_raw_length'],flush=True)


if __name__=='__main__':
    main()
