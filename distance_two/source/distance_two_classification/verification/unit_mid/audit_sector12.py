"""Independently certify the complete length-28 unit-check, twelve-logical-row Pareto task."""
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


def check_anchor(raw, result):
    assert result['canonicalization']=='line-product-graph-v2' and result['intrinsic_k']==12
    words=result['output_words']
    assert physical_image(raw['logical_rows'],result['witness']['basis_in_logical_rows'])==words
    return word_id('GQ12_',words)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists()
    evidence={}
    def bind(path):
        evidence[str(path.relative_to(D2))]=sha(path)
        return evidence[str(path.relative_to(D2))]
    package=D2/'results/unit-mid-q12-v1'
    receipt_path=package/'unit12-pareto-task.json'
    identity_path=package/'identity.json'
    receipt=read(receipt_path);identity=read(identity_path)
    bind(receipt_path)
    assert bind(identity_path)==receipt['identity_sha256']
    domain=D2/'baseline/tasks27-28.json'
    assert bind(domain)==receipt['domain_sha256']
    ledger=D2/'verification/selfdual_descent/projective-chain28-audit.json'
    downstream=D2/'verification/projective_stream/n28-q10-audit.json'
    assert read(downstream)['anchor_audit_sha256']==bind(ledger) and read(ledger)['status']=='PASS'
    trusted=next(v for v in read(ledger)['levels'] if v['k']==12 and v['n']==28)
    task=receipt['task'];assert read(domain)['tasks'][task['index']]==task
    assert (task['index'],task['n'],task['k'],task['r'])==(1100,28,12,1)
    corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283'
    manifest=read(corpus/'manifest.json')
    assert bind(corpus/'manifest.json')==identity['input_manifest_sha256']
    level=manifest['levels']['12']
    raw_path=D2/level['raw_path']
    proof_path=D2/level['proof_path']
    assert bind(proof_path)==level['proof_sha256'] and read(proof_path)['raw_sha256']==bind(raw_path)==receipt['raw_sha256']
    physical_ledger=raw_path.with_name('q12-ledger.jsonl')
    assert bind(physical_ledger)==trusted['ledger_sha256']==read(proof_path)['ledger_sha256']
    assert trusted['independent_reference']['exact_physical_subspaces_matched']==trusted['projective_orbits']
    raw=[json.loads(line) for line in raw_path.open()]
    census=raw.pop()
    for row,line in zip(raw,physical_ledger.open(),strict=True):
        flag=json.loads(line)
        assert row['logical_rows']==flag['logical_rows'] and row['orbit_size']==flag['orbit_size']
    assert census==receipt['projective_census'] and len(raw)==trusted['projective_orbits']==census['nonzero_representatives']
    normal_file=HERE/'laptop-intrinsic12.json.gz'
    bind(normal_file);cross=json.loads(gzip.decompress(normal_file.read_bytes()))
    assert cross['raw_sha256']==sha(raw_path) and cross['physical']==len(raw) and cross['k']==12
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
    prior12={oid:r['words'] for oid,r in prior.items() if r['q']==12}
    parent_path=D2/'results/frontier-through28-projective-partial.json';bind(parent_path);parent=read(parent_path)
    assert all(prior12[r['output_id']]==r['output_words'] for r in parent['protocols'] if r['intrinsic_k']==12)
    omitted=set(cross['degenerate_indices'])
    assert omitted==set(receipt['coverage']['degenerate_indices'])=={i for i,r in enumerate(raw) if r['intrinsic_k']<12}
    costs=Counter()
    for i in omitted:
        r=raw[i];w=force(28,r['check_rows'],r['logical_rows'],r['intrinsic_k'])
        assert w['n']<=26
        costs[w['n']]+=1
    assert receipt['coverage']['through27_certification_sha256']==bind(D2/'results/through27-certification.json')
    assert receipt['coverage']['dominance_theorem_sha256']==bind(D2/'verification/alternating_reduction/forced-pair-controls.json')
    anchor_file=HERE/'output/legacy-anchor-import-verified/q12-anchors.jsonl'
    import_audit=HERE/'output/legacy-anchor-import-verified/audit.json'
    metadata=read(import_audit)
    assert metadata['passed'] and bind(import_audit)==receipt['evidence']['legacy_import_sha256']
    assert bind(anchor_file)==metadata['levels']['12']['file_sha256']
    anchors={}
    for line in anchor_file.open():
        r=json.loads(line)
        if r['q']==12:
            i=r['index'];assert i not in anchors
            anchors[i]=check_anchor(raw[i],r['result']);assert anchors[i]==r['output_id']
    target=D2/'results/perlmutter/unit-mid-fallback-812f9bd32c3f6275'
    source=read(target/'receipt.json');assert source['complete'] and bind(target/'receipt.json')==receipt['evidence']['targeted_native_receipt_sha256']
    binary=HERE/'output/legacy-builds/perlmutter/tensor-worker-length31';build=binary.with_suffix('.build.json')
    assert bind(build)==source['identity']['build_sha256'] and bind(binary)==read(build)['binary_sha256']==source['identity']['binary_sha256']
    for path,digest in read(build)['inputs']['sources'].items():
        assert sha(D2.parent/path)==digest
    for entry in source['results']:
        i=entry['index'];path=target/f'{i}.json';r=read(path)
        assert bind(path)==entry['sha256'] and r['raw']==raw[i] and r['identity']==source['identity'] and i not in anchors
        anchors[i]=check_anchor(raw[i],r['result'])
    groups=defaultdict(list);registered={};found=set();prior_seen=set();bounded=0
    for address,normal in cross['results']:
        assert normal['q']==12
        if isinstance(address,str):
            assert address not in prior_seen and normal['bounded'];prior_seen.add(address)
            assert image(12,prior12[address],normal['basis'])==normal['words']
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
    assert prior_seen==prior12.keys() and found==set(range(len(raw)))-omitted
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
            assert key.startswith('bounded-') and oid=='NQ12_'+key.removeprefix('bounded-')
        if oid in prior12:
            assert oid==registered[key] and c['output_words']==prior12[oid]
        assert c['canonicalization']==row['canonicalization']==('line-product-graph-v2' if oid.startswith('GQ12_') else 'intrinsic-spanning-graph-1024-v1')
        assert oid==word_id(oid.split('_')[0]+'_',c['output_words'])
        assert raw[i].keys()-{'kind'}<=row.keys() and all(raw[i][f]==row[f] for f in raw[i] if f!='kind')
        assert physical_image(raw[i]['logical_rows'],basis)==row['output_words']==c['output_words']
        replay.replay_schedule(raw[i],row)
    assert table.keys()==receipt['basis_witnesses'].keys() and receipt['task_complete_for_pareto']
    result=dict(status='PASS',task=task,physical=len(raw),intrinsic12=len(found),bounded_physical=bounded,
                fallback_physical=len(found)-bounded,strictly_dominated=len(omitted),shortened_lengths=costs,
                output_classes=len(classes),normalized_primary_ids=sum(oid.startswith('NQ12_') for oid in table),
                prior_intrinsic12_ids_checked=len(prior12),all_schedules_replayed=True,
                cross_platform_complete_keys=True,source_sha256=sha(Path(__file__)),evidence=evidence)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(result['physical'],result['output_classes'],result['normalized_primary_ids'])


if __name__=='__main__':
    main()
