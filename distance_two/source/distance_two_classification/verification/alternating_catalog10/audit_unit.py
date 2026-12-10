"""Certify the unit-28 ten-row output receipt against the full independent cubic catalog."""
import argparse
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

from check_arrays import HERE,LAYOUT,header,sha
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification/alternating_reduction'));from audit_even import force
spec=importlib.util.spec_from_file_location('physical_replay',D2/'baseline/projective_processing/verify.py')
replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)


def read(path):return json.loads(path.read_bytes())


def run_keys(exe,keys,out,workers):
    def one(start):
        part=keys[start:start+8192]
        input_path=out/f'words-{start:09}.bin';result=out/f'hashes-{start:09}.bin'
        with input_path.open('wb') as f:
            for v in part:f.write(struct.pack('<3Q',*v))
        subprocess.run([str(exe),str(input_path),str(result)],check=True)
        data=result.read_bytes();assert len(data)==16*len(part)
        return list(struct.iter_unpack('<2Q',data))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(keys,(v for block in pool.map(one,range(0,len(keys),8192)) for v in block),strict=True))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('work',type=Path)
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args();assert __debug__ and not args.output.exists() and args.workers>0
    evidence={}
    def bind(path):
        evidence[str(path.resolve().relative_to(D2))]=sha(path);return evidence[str(path.resolve().relative_to(D2))]
    bounds=D2/'results/alternating10-input-bounds/bounds.json';b=read(bounds);bind(bounds)
    assert b['status']=='PASS' and b['complete_catalog_invariant_replayed'] and b['number_of_intrinsic10_outputs']==3691212
    for f,h in b['evidence'].items():assert sha(D2/f)==h
    raw_aud=D2/'results/alternating10-physical28/audit.json';raw_desc=read(raw_aud);bind(raw_aud)
    assert b['evidence'][str(raw_aud.relative_to(D2))]==sha(raw_aud)
    hash_path=raw_aud.with_name('physical-hashes-u64le.bin')
    assert bind(hash_path)==raw_desc['physical_hashes_sha256']
    physical_hash=array('Q');physical_hash.frombytes(hash_path.read_bytes())
    n=raw_desc['physical_candidates'];assert len(physical_hash)==n
    pkg=D2/'results/unit-mid-q10-v1';receipt_path=pkg/'unit10-pareto-task.json';receipt=read(receipt_path);bind(receipt_path)
    identity=read(pkg/'identity.json');assert bind(pkg/'identity.json')==receipt['identity_sha256']
    corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283';m=read(corpus/'manifest.json')
    assert bind(corpus/'manifest.json')==identity['input_manifest_sha256']
    assert bind(corpus/'registry.json')==identity['prior_registry_sha256']
    parent=D2/'results/frontier-through28-projective-partial.json'
    assert bind(parent)==identity['prior_frontier_sha256']
    domain=D2/'baseline/tasks27-28.json'
    assert receipt['task']==read(domain)['tasks'][1098] and receipt['domain_sha256']==bind(domain)
    assert receipt['task']['r']==1 and receipt['task']['k']==10 and receipt['task']['n']==28
    prior={oid:tuple(r['words']) for oid,r in read(corpus/'registry.json')['classes'].items() if r['q']==10}
    assert all(prior[r['output_id']]==tuple(r['output_words']) for r in read(parent)['protocols'] if r['intrinsic_k']==10)
    def decode(label):
        assert label.startswith('bounded-') and len(label)==56
        return tuple(int(label[j:j+16],16) for j in (8,24,40))
    classes=identity['classes']
    keys=set(prior.values())
    for label,v in classes.items():
        keys.update([decode(label),tuple(v['output_words'])])
    args.work.mkdir(parents=True,exist_ok=True);exe=args.work/'hash-words'
    subprocess.run(['c++','-O3','-std=c++20','-I'+str(HERE/'source'),str(HERE/'hash_words.cpp'),'-o',str(exe)],check=True)
    answers=run_keys(exe,sorted(keys),args.work,args.workers)
    old={}
    for oid,w in prior.items():
        flag,h=answers[w]
        if flag:
            assert h not in old;old[h]=oid
    rows={r['output_id']:r for r in receipt['candidates']}
    assert len(classes)==len(rows)==len(receipt['candidates'])==receipt['coverage']['exact_output_classes']
    assert set(rows)==receipt['basis_witnesses'].keys()
    short=set(receipt['coverage']['degenerate_indices'])
    assert receipt['coverage']['degenerate_strictly_dominated_through26']
    assert receipt['coverage']['through27_certification_sha256']==bind(D2/'results/through27-certification.json')
    assert receipt['coverage']['dominance_theorem_sha256']==bind(D2/'verification/alternating_reduction/forced-pair-controls.json')
    seen=bytearray(n);representatives={};external={}
    for key,v in classes.items():
        oid=v['output_id'];words=tuple(v['output_words']);flag,h=answers[words]
        assert flag==1 and answers[decode(key)]==(1,h) and h not in external
        assert oid==('NQ10_' if oid.startswith('NQ10_') else 'GQ10_')+''.join(f'{x:016x}' for x in words)
        if h in old:
            assert oid==old[h] and words==prior[oid] and v['canonicalization']=='pairing-product-graph-v1'
        else:
            assert oid=='NQ10_'+key[8:] and v['canonicalization']=='intrinsic-spanning-graph-1024-v1'
        assert tuple(rows[oid]['output_words'])==words and rows[oid]['canonicalization']==v['canonicalization']
        external[h]=oid
        i=v['representative_index'];members=v['physical_indices']
        assert i in members and i not in representatives;representatives[i]=oid
        for j in members:
            assert 0<=j<n and not seen[j] and physical_hash[j]==h
            seen[j]=1
    assert seen.count(0)==len(short) and all(0<=j<n and not seen[j] for j in short)
    level=m['levels']['10'];raw_path=D2/level['raw_path'];assert bind(raw_path)==raw_desc['raw_sha256']==receipt['raw_sha256']
    lengths=Counter()
    with raw_path.open() as f:
        for i,line in enumerate(f):
            r=json.loads(line)
            if i==n:
                assert r==receipt['projective_census']==level['census'] and not f.readline();break
            if i in short:
                assert 0<r['intrinsic_k']<10
                shorter=force(28,r['check_rows'],r['logical_rows'],r['intrinsic_k'])
                assert shorter['n']<=26;lengths[shorter['n']]+=1
            else:
                assert r['intrinsic_k']==10
                if i in representatives:
                    oid=representatives[i];row=rows[oid];basis=receipt['basis_witnesses'][oid]
                    assert all(r[name]==row[name] for name in r if name!='kind')
                    replay.replay_basis(r,basis,10,row['output_words'])
                    assert external[answers[tuple(row['output_words'])][1]]==oid
                    replay.replay_schedule(r,row)
    assert i==n and sum(lengths.values())==len(short)
    hpath=HERE/'source/hashes.npy';offset=header(hpath,LAYOUT['hashes'])
    all_hash=array('Q')
    with hpath.open('rb') as f:f.seek(offset);all_hash.fromfile(f,LAYOUT['hashes'][1][0])
    crosswalk={idx:external[h] for idx,h in enumerate(all_hash) if h in external};assert len(crosswalk)==len(classes)
    cpath=args.work/'catalog-to-output-ids.json';cpath.write_text(json.dumps(crosswalk,separators=(',',':'))+'\n');bind(cpath)
    result=dict(status='PASS',task=receipt['task'],physical=n,strictly_dominated=len(short),shortened_lengths=lengths,
                nondegenerate=n-len(short),output_classes=len(classes),prior_registered_intrinsic10=len(prior),prior_alternating_in_registry=len(old),
                original_primary_ids=sum(oid.startswith('GQ10_') for oid in rows),normalized_primary_ids=sum(oid.startswith('NQ10_') for oid in rows),
                all_schedules_replayed=True,cross_platform_complete_keys=True,
                method='Every physical member, published normalizer word, primary output word and earlier identity compared with the independently verified complete binary cubic invariant. Explicit representatives and their schedules replayed.',
                evidence=evidence,source_sha256=sha(Path(__file__)),word_hash_source_sha256=sha(HERE/'hash_words.cpp'),word_hash_binary_sha256=sha(exe))
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(n,len(classes),result['normalized_primary_ids'],flush=True)


if __name__=='__main__':main()
