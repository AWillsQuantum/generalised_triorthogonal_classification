"""Reconstruct matrices, primary IDs and schedules from the verified length-32 width decisions."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

from group_raw import read,sha

D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'verification/spanning_tensor'))
from prove_groups import combine,replay
sys.path.insert(0,str(D2.parent/'research/verification'))
from width import schedule


def readgz(p):return json.loads(gzip.decompress(p.read_bytes()))


def inverse(basis):
    pivots={}
    for j,v in enumerate(basis):
        c=1<<j
        while v.bit_length() in pivots:
            p,t=pivots[v.bit_length()];v^=p;c^=t
        assert v;pivots[v.bit_length()]=v,c
    result=[]
    for j in range(len(basis)):
        v=1<<j;c=0
        while v:
            p,t=pivots[v.bit_length()];v^=p;c^=t
        assert combine(basis,c)==1<<j;result.append(c)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('inventory','members','normal','inputs','widths','anchors','output'):ap.add_argument(n,type=Path)
    a=ap.parse_args();assert __debug__ and not a.output.exists()
    inp=read(a.inputs/'manifest.json');inv=read(a.inventory);norm=readgz(a.normal);members=read(a.members/'publication.json')
    assert inp['status']==inv['status']==norm['status']==members['status']=='PASS'
    assert inp['normalization_sha256']==sha(a.normal) and inp['members_sha256']==sha(a.members/'publication.json')
    assert inp['inventory_sha256']==members['inventory_sha256']==sha(a.inventory)
    earlier=readgz(a.anchors);assert earlier['status']=='PASS' and not earlier['unbounded']
    oldcert=D2/'results/nonzero-diagonal-through31/certificate.json';prev=read(oldcert)
    assert prev['complete_within_scope'] and prev['output_classes']==len(earlier['bounded'])==earlier['named_classes']
    assert earlier['input_frontiers']['results/nonzero-diagonal-through31/frontier.json.gz']==prev['frontier_sha256']
    named=dict(earlier['bounded'])
    historical=D2/'results/verified-named-nonalternating-28-29-31-33.json.gz';more=readgz(historical)
    for k,v in more['bounded'].items():
        if k in named:assert v['output_id']==named[k]['output_id']
        else:named[k]=v
    classes=inp['classes'];src_hash=sha(a.inputs/'manifest.json')
    checks,paths,source_count={}, {},0
    identity=None;wins=defaultdict(dict);all_classes=set();width_corpus={}
    for j in range(2):
        path=a.widths/f'lane-{j}-of-2.json';result=read(path);assert result['status']=='PASS'
        assert result['identity']['input_sha256']==src_hash and result['identity']['driver_sha256']==sha(Path(__file__).with_name('odd_width.py'))
        assert result['identity']['native_sha256']==sha(a.widths/'pareto-width')
        if identity is not None:assert identity==result['identity']
        identity=result['identity'];assert {int(i) for i in result['buckets']}==set(range(j,inp['number_of_buckets'],2))
        checks[path.name]=sha(path)
        for s,h in result['buckets'].items():
            b=int(s);p=a.widths/f'bucket-{b:03}.json.gz';assert sha(p)==h
            d=readgz(p);assert d['status']=='PASS' and d['identity']==identity and d['bucket']==b
            assert d['input_sha256']==inp['files'][f'width-{b:03}.txt.gz']
            if b==0:
                ctrl=D2/'results/diagonal32-width-control-1231/bucket-000.json.gz'
                if ctrl.exists():
                    local=readgz(ctrl)
                    if local['identity']['input_sha256']==src_hash:assert local['groups']==d['groups']
            paths[p.name]=h;total=0
            for si,g in d['groups'].items():
                strong=classes[int(si)];assert strong not in all_classes and g['orbits']==inp['counts'][si]
                total+=g['orbits'];all_classes.add(strong);lastN=0;lastW=99
                prior=earlier['bounded'].get(strong,{}).get('costs',[])
                for idx,ord_,N,w,order in g['winners']:
                    assert N>lastN and w<lastW;lastN,lastW=N,w
                    if any(n<32 and pN<=N and pw<=w for n,pN,pw in prior):continue
                    assert ord_ not in wins[idx]
                    wins[idx][ord_]=(strong,N,w,order)
                width_corpus[strong]=g['corpus_sha256']
            assert total==d['physical'];source_count+=total
    assert all_classes==set(classes) and source_count==inp['physical_orbits']
    raw_winners=[];wanted=set()
    for idx,choices in sorted(wins.items()):
        path,raw_hash,num=inv['tasks'][str(idx)]
        f=D2/path;assert sha(f)==raw_hash
        mf=a.members/f'task-{idx:08}.json.gz';assert sha(mf)==members['receipts'][str(idx)]
        m=readgz(mf);assert m['identity']['raw_sha256']==raw_hash and len(m['members'])==num
        got=0
        with f.open() as raw:
            for ordinal,line in enumerate(raw):
                if ordinal not in choices:continue
                r=json.loads(line);assert r['n']==32 and r['d_Z']==2 and r['r']>=3
                weak,B=m['members'][ordinal];wanted.add(weak)
                raw_winners.append((r,weak,B,choices[ordinal],idx,ordinal));got+=1
        assert got==len(choices)
    translated={}
    for run,h in norm['input_runs'].items():
        root=D2/run;proof=read(root/'normalization.json');assert sha(root/'normalization.json')==h
        for start,h in proof['blocks'].items():
            p=root/f'block-{int(start):08}.jsonl.gz';assert sha(p)==h
            for line in gzip.decompress(p.read_bytes()).splitlines():
                tag,r=json.loads(line)
                if tag in wanted:
                    assert r['bounded'] and tag not in translated
                    translated[tag]=(str(r['q'])+'_'+''.join(f'{x:016x}' for x in r['words']),r['basis'])
    assert translated.keys()==wanted
    rows=[]
    for raw,weak,B,(strong,N,w,order),idx,ordinal in raw_winners:
        q=raw['intrinsic_k'];assert N==raw['k']+raw['r'] and w>=raw['k']+1 and translated[weak][0]==strong
        physical_basis=[combine(B,x) for x in translated[weak][1]]
        if strong in named:
            record=named[strong];oid=record['output_id'];basis=[combine(physical_basis,x) for x in inverse(record['basis'])]
            canonical='lexicographic' if q<=6 else 'pairing-product-graph-v1'
        else:
            oid='NQ'+strong;basis=physical_basis;canonical='intrinsic-spanning-graph-1024-v1'
        packed=oid.split('_')[1];words=[int(packed[i:i+16],16) for i in range(0,len(packed),16)]
        replay(raw,dict(q=q,grouped=True,basis_in_logical_rows=basis,key=words))
        matrix=[format(v,'032b')[::-1] for v in raw['logical_rows']+raw['check_rows']]
        timing=schedule(matrix,raw['k'],order);assert timing['width']==w
        rows.append(dict(raw,kind='candidate',output_id=oid,output_words=words,canonicalization=canonical,
                         generator_matrix_rows=matrix,schedule=timing,N=N,w=w,normalized_key=strong,
                         output_basis_in_logical_rows=basis,source_task=idx,source_ordinal=ordinal,
                         exact_global_minimum_input_32=strong not in earlier['bounded'],unconditional_pareto_triple=N==q+3 and w==q+1))
    rows.sort(key=lambda r:(r['intrinsic_k'],r['output_id'],r['N'],r['w']))
    new=set(classes)-earlier['bounded'].keys()
    assert new=={r['normalized_key'] for r in rows if r['exact_global_minimum_input_32']}
    output=dict(status='PASS',scope='Verified length-32 nonzero-diagonal candidates relative to the complete through-31 frontier.',
                complete_for_all_length32=not inp['missing_tasks'],outstanding_tasks=inp['missing_tasks'],physical_orbits=source_count,
                verified_classes=len(classes),new_classes_with_exact_minimum_input_32=len(new),
                survivor_rows=len(rows),unconditional_pareto_triples=sum(r['unconditional_pareto_triple'] for r in rows),
                widths_identity=identity,lane_receipts=checks,bucket_receipts=paths,physical_inventory_sha256=sha(a.inventory),
                normalization_sha256=sha(a.normal),previous_certificate_sha256=sha(oldcert),previous_ids_sha256=sha(a.anchors),
                additional_legacy_anchors_sha256=sha(historical),source_sha256=sha(Path(__file__)))
    a.output.mkdir(parents=True);f=a.output/'witnesses.json.gz'
    f.write_bytes(gzip.compress(json.dumps(dict(output,protocols=rows),separators=(',',':')).encode(),mtime=0))
    output['witness_sha256']=sha(f);(a.output/'certificate.json').write_text(json.dumps(output,indent=2)+'\n')
    print(source_count,len(classes),len(new),len(rows),output['unconditional_pareto_triples'],flush=True)


if __name__=='__main__':main()
