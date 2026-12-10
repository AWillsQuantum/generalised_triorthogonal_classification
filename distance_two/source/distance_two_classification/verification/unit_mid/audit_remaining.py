"""Independently certify the length-28 unit-check Pareto task with ten or eleven logical rows."""
import argparse
from collections import Counter, defaultdict
import gzip
import importlib.util
import json
from pathlib import Path
import sys

from replay_intrinsic import D2, HERE, physical_image, sha
sys.path.insert(0,str(D2/'verification/alternating_reduction'))
from audit_even import force
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import image

spec=importlib.util.spec_from_file_location('physical_replay',D2/'baseline/projective_processing/verify.py')
replay=importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def read(path):
    return json.loads(path.read_bytes())


def word_id(prefix, words):
    return prefix+''.join(f'{word:016x}' for word in words)


def check_anchor(raw, result, k):
    assert result['canonicalization']=='pairing-product-graph-v1' and result['intrinsic_k']==k
    words=result['output_words']
    assert physical_image(raw['logical_rows'],result['witness']['basis_in_logical_rows'])==words
    return word_id(f'GQ{k}_',words)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dimension',type=int,choices=(10,11))
    parser.add_argument('output',type=Path)
    args=parser.parse_args();k=args.dimension
    assert __debug__ and not args.output.exists()
    evidence={}
    def bind(path):
        evidence[str(path.relative_to(D2))]=sha(path)
        return evidence[str(path.relative_to(D2))]
    package=D2/f'results/unit-mid-q{k}-v1'
    receipt_path=package/f'unit{k}-pareto-task.json'
    identity_path=package/'identity.json'
    receipt=read(receipt_path);identity=read(identity_path)
    bind(receipt_path)
    assert bind(identity_path)==receipt['identity_sha256']
    domain=D2/'baseline/tasks27-28.json'
    assert bind(domain)==receipt['domain_sha256']
    ledger=D2/'verification/selfdual_descent/projective-chain28-audit.json'
    downstream=D2/'verification/projective_stream/n28-q10-audit.json'
    assert read(downstream)['anchor_audit_sha256']==bind(ledger) and read(ledger)['status']=='PASS'
    assert read(downstream)['status']=='PASS'
    bind(downstream)
    trusted=next(v for v in read(downstream)['levels'] if v['k']==k and v['n']==28)
    task=receipt['task'];assert read(domain)['tasks'][task['index']]==task
    assert (task['index'],task['n'],task['k'],task['r'])==(1088+k,28,k,1)
    corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283'
    manifest=read(corpus/'manifest.json')
    assert bind(corpus/'manifest.json')==identity['input_manifest_sha256']
    level=manifest['levels'][str(k)]
    raw_path=D2/level['raw_path']
    proof_path=D2/level['proof_path']
    assert bind(proof_path)==level['proof_sha256'] and read(proof_path)['raw_sha256']==bind(raw_path)==receipt['raw_sha256']
    physical_ledger=raw_path.with_name(f'q{k}-ledger.jsonl')
    assert bind(physical_ledger)==trusted['ledger_sha256']==read(proof_path)['ledger_sha256']
    assert sha(proof_path)==trusted['proof_sha256'] and sha(raw_path)==trusted['raw_sha256']
    assert trusted['projective_orbits']==trusted['nonzero_orbits']
    raw=[json.loads(line) for line in raw_path.open()]
    census=raw.pop()
    for row,line in zip(raw,physical_ledger.open(),strict=True):
        flag=json.loads(line)
        assert row['logical_rows']==flag['logical_rows'] and row['orbit_size']==flag['orbit_size']
    assert census==receipt['projective_census'] and len(raw)==trusted['projective_orbits']==census['nonzero_representatives']
    normal_file=HERE/f'laptop-intrinsic{k}.json.gz'
    bind(normal_file);cross=json.loads(gzip.decompress(normal_file.read_bytes()))
    assert cross['raw_sha256']==sha(raw_path) and cross['physical']==len(raw) and cross['k']==k
    assert cross['verifier_sha256']==bind(HERE/'replay_intrinsic.py')
    assert cross['normalizer_sha256']==manifest['normalizer_source_sha256']==bind(D2/'verification/intrinsic_normalization/normalize.cpp')
    platform=D2/'results/perlmutter/unit-mid-4493b9b8d6ae1cb3'
    observed={}
    for part in level['part_tags']:
        out=platform/part/'answers.jsonl'
        assert bind(out)==read(platform/part/'receipt.json')['output_sha256']
        for line in out.open():
            v=json.loads(line);assert v['index'] not in observed;observed[v['index']]=v
    assert set(observed)==set(range(len(raw)))
    prior=read(corpus/'registry.json')['classes']
    assert bind(corpus/'registry.json')==cross['registry_sha256']==identity['prior_registry_sha256']
    prior_ids={oid:r['words'] for oid,r in prior.items() if r['q']==k}
    parent_path=D2/'results/frontier-through28-projective-partial.json';bind(parent_path);parent=read(parent_path)
    assert all(prior_ids[r['output_id']]==r['output_words'] for r in parent['protocols'] if r['intrinsic_k']==k)
    omitted=set(cross['degenerate_indices'])
    assert omitted==set(receipt['coverage']['degenerate_indices'])=={i for i,r in enumerate(raw) if r['intrinsic_k']<k}
    costs=Counter()
    for i in omitted:
        r=raw[i];w=force(28,r['check_rows'],r['logical_rows'],r['intrinsic_k'])
        assert w['n']<=26
        costs[w['n']]+=1
    assert receipt['coverage']['through27_certification_sha256']==bind(D2/'results/through27-certification.json')
    assert receipt['coverage']['dominance_theorem_sha256']==bind(D2/'verification/alternating_reduction/forced-pair-controls.json')
    anchors={}
    if k==11:
        import_audit=HERE/'output/legacy-anchor-import-verified/audit.json'
        metadata=read(import_audit)
        anchor_file=import_audit.with_name('q11-anchors.jsonl')
        assert metadata['passed'] and bind(import_audit)==receipt['evidence']['legacy_import_sha256']
        assert bind(anchor_file)==metadata['levels']['11']['file_sha256']
        for line in anchor_file.open():
            record=json.loads(line)
            if record['q']==k:
                i=record['index'];assert i not in anchors
                anchors[i]=check_anchor(raw[i],record['result'],k)
                assert anchors[i]==record['output_id']
        target=D2/'results/perlmutter/unit-mid-fallback11-1f0e979404fbd688'
        source=D2/'staging/unit-mid-fallback11-1f0e979404fbd688'
        requested=source/'fallback-q11-targets.json'
        environment=read(target/'inputs.json')
        assert bind(requested)==environment['input_sha256']==receipt['evidence']['targeted_input_sha256']
        assert read(requested)['raw_sha256']==sha(raw_path)
        manifest_path=source/'manifest.json'
        assert bind(manifest_path)==receipt['evidence']['targeted_driver_manifest_sha256']
        assert environment['driver_sha256']==bind(source/'fallback_batch.py')==read(manifest_path)['fallback_batch.py']
        binary=HERE/'output/legacy-builds/perlmutter/tensor-worker-length31'
        build=binary.with_suffix('.build.json')
        assert bind(build)==environment['build_sha256']==receipt['evidence']['targeted_build_sha256']
        assert bind(binary)==read(build)['binary_sha256']==environment['binary_sha256']
        for path,digest in read(build)['inputs']['sources'].items():
            assert sha(D2.parent/path)==digest
        expected=receipt['evidence']['targeted_files']
        assert len(expected)==len(read(requested)['records'])
        for entry in read(requested)['records']:
            i=entry['index'];path=target/f'{i}.json';record=read(path)
            assert i not in anchors and bind(path)==expected[str(i)]
            assert record['index']==i and record['raw']==entry['raw']==raw[i] and record['identity']==environment
            anchors[i]=check_anchor(raw[i],record['result'],k)
    groups=defaultdict(list);registered={};found=set();prior_seen=set();fallback_registered=set();bounded=0
    for address,normal in cross['results']:
        assert normal['q']==k
        if isinstance(address,str):
            assert address not in prior_seen and address in prior_ids;prior_seen.add(address)
            if not normal['bounded']:
                assert address.startswith(f'GQ{k}_') and address==word_id(f'GQ{k}_',prior_ids[address])
                fallback_registered.add(address)
                continue
            assert image(k,prior_ids[address],normal['basis'])==normal['words']
            key=word_id('bounded-',normal['words']);assert key not in registered;registered[key]=address
            continue
        i=address;assert i not in found and i not in omitted;found.add(i)
        pm=observed[i]['normalization']
        assert pm['bounded']==normal['bounded']
        if normal['bounded']:
            assert pm['words']==normal['words']==physical_image(raw[i]['logical_rows'],normal['basis'])
            key=word_id('bounded-',normal['words']);bounded+=1
        else:
            key='fallback-'+anchors[i]
        groups[key].append(i)
    assert prior_seen==prior_ids.keys() and found==set(range(len(raw)))-omitted
    assert set(identity['known_fallback_ids'])==fallback_registered
    classes=identity['classes'];assert classes.keys()==groups.keys()
    table={r['output_id']:r for r in receipt['candidates']}
    assert len(table)==len(classes)==len(receipt['candidates'])
    for key,indices in groups.items():
        c=classes[key];i=c['representative_index'];assert i in indices and sorted(indices)==c['physical_indices']
        oid=c['output_id'];row=table[oid];basis=receipt['basis_witnesses'][oid]
        aliases=sorted({anchors[i] for i in indices if i in anchors});assert len(aliases)<=1 and aliases==c['legacy_aliases']
        if key in registered:
            assert oid==registered[key] and (not aliases or aliases==[oid])
        elif aliases:
            assert oid==aliases[0]
        else:
            assert key.startswith('bounded-') and oid==f'NQ{k}_'+key.removeprefix('bounded-')
        if oid in prior_ids:
            assert c['output_words']==prior_ids[oid]
            assert (key in registered and oid==registered[key]) or (key=='fallback-'+oid and oid in fallback_registered)
        assert c['canonicalization']==row['canonicalization']==('pairing-product-graph-v1' if oid.startswith(f'GQ{k}_') else 'intrinsic-spanning-graph-1024-v1')
        assert oid==word_id(oid.split('_')[0]+'_',c['output_words'])
        assert raw[i].keys()-{'kind'}<=row.keys() and all(raw[i][f]==row[f] for f in raw[i] if f!='kind')
        assert physical_image(raw[i]['logical_rows'],basis)==row['output_words']==c['output_words']
        replay.replay_schedule(raw[i],row)
    assert table.keys()==receipt['basis_witnesses'].keys() and receipt['task_complete_for_pareto']
    result=dict(status='PASS',task=task,physical=len(raw),nondegenerate_intrinsic=len(found),bounded_physical=bounded,
                fallback_physical=len(found)-bounded,strictly_dominated=len(omitted),shortened_lengths=costs,
                output_classes=len(classes),normalized_primary_ids=sum(oid.startswith(f'NQ{k}_') for oid in table),
                prior_intrinsic_ids_checked=len(prior_ids),all_schedules_replayed=True,
                cross_platform_complete_keys=True,source_sha256=sha(Path(__file__)),evidence=evidence)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(result['physical'],result['output_classes'],result['normalized_primary_ids'])


if __name__=='__main__':
    main()
