"""Verify an explicitly scoped identity registry and all158 physical protocols."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'))
from independent_audit import image,sha
from independent_physical import physical_words
spec=importlib.util.spec_from_file_location('unit_high_physical_replay',D2/'baseline/projective_processing/verify.py')
REPLAY=importlib.util.module_from_spec(spec);spec.loader.exec_module(REPLAY)


def read(path):return json.loads(path.read_bytes())


def verify(manifest_path,receipt_path,domain_path,expected_identity,parent_identity=None):
    if sha(manifest_path)!=expected_identity:raise ValueError('Identity manifest differs from trusted pin')
    identity=read(manifest_path);receipt=read(receipt_path);domain=read(domain_path)
    assert identity['schema']=='d2-unit-high-identity-v1' and receipt['schema']=='d2-unit-high-task-v1'
    assert identity['intrinsic_dimension']==13 and identity['maximum_input_length']==receipt['maximum_identity_scope_length']==29
    assert 28<=domain['maximum_length']<=29 and sha(domain_path)==identity['domain_sha256']
    task=identity['task'];index=task['index'];assert domain['tasks'][index]==task
    assert (task['n'],task['r'],task['k'],task['check_rows'])==(28,1,13,[(1<<28)-1])
    assert [t for t in domain['tasks'] if t['k']>=13]==[task]
    for relative,digest in identity['sources'].items():assert sha(ROOT/relative)==digest
    sector_path=D2/'results/sector-q13-through29.json';sector=read(sector_path)
    assert sha(sector_path)==identity['sector_sha256'] and sector['sector_complete']
    audit_path=D2/'verification/intrinsic_normalization/independent-sectors-final.json';audit=read(audit_path)
    assert sha(audit_path)==identity['independent_sector_audit_sha256'] and audit['status']=='PASS'
    assert next(s for s in audit['sectors'] if s['intrinsic_dimension']==13)['sector_sha256']==sha(sector_path)
    for relative,digest in sector['evidence'].items():assert sha(D2/relative)==digest
    raw_path=D2/'verification/selfdual-seeds/n28/q13-raw.jsonl';proof_path=raw_path.with_name('q13-ledger.proof.json')
    assert sha(raw_path)==identity['raw_sha256'] and sha(proof_path)==identity['ledger_proof_sha256']
    raw=[json.loads(s) for s in raw_path.open()];census=raw.pop();proof=read(proof_path)
    assert census==proof['census']==receipt['census'] and len(raw)==158==census['nonzero_representatives']
    assert sum(r['orbit_size'] for r in raw)==census['weighted_nonzero']
    expected_inputs=dict(task=task,domain_sha256=sha(domain_path),mode='orbits',worker_sha256=proof['worker_sha256'],
        execution=dict(kind='unit-high-finite-sector-v1',identity_sha256=sha(manifest_path)))
    assert receipt['inputs']==expected_inputs and receipt['identity_sha256']==sha(manifest_path)
    assert receipt['worker_stdout_sha256']==sha(raw_path)
    direct=D2/'results/engaging/descent-773e90f614396ee6-protocol-n28/direct-q13'
    assert sha(direct/'inputs.json')==identity['direct_inputs_sha256']
    build=D2/'baseline/length30_31/build-engaging/tensor-worker-length31.build.json'
    assert sha(build)==identity['direct_build_sha256']==read(direct/'inputs.json')['build_sha256']
    anchors={}
    for relative,digest in identity['legacy_witness_files'].items():
        path=D2/relative;assert path.parent==direct and sha(path)==digest
        i=int(path.stem);value=read(path);dimension=raw[i]['intrinsic_k']
        scheme='lexicographic' if dimension<=6 else 'pairing-product-graph-v1' if dimension<=11 else 'line-product-graph-v2'
        assert value['canonicalization']==scheme and value['intrinsic_k']==dimension
        REPLAY.replay_basis(raw[i],value['witness']['basis_in_logical_rows'],dimension,value['output_words'])
        name=('Q' if dimension<=6 else 'GQ')+str(dimension)+'_'+''.join(f'{v:016x}' for v in value['output_words'])
        anchors[i]=(name,value)
    if identity['parent_identity_sha256'] is not None:
        assert parent_identity is not None and sha(parent_identity)==identity['parent_identity_sha256']
        parent=read(parent_identity)
        assert parent['sector_sha256']==identity['sector_sha256']
        for label,old in parent['classes'].items():
            new=identity['classes'][label]
            assert all(new[field]==old[field] for field in ('output_id','output_words','canonicalization','physical_indices'))
            assert set(old['legacy_aliases'])<=set(new['legacy_aliases'])
    elif parent_identity is not None:raise ValueError('Unexpected parent registry')
    classes=identity['classes'];sectors={r['local_output_label']:r for r in sector['frontier']}
    assert set(classes)==set(sectors) and len(classes)==135
    membership={};names=set();legacy_aliases={}
    for label,entry in classes.items():
        indices=[r['index'] for r in sectors[label]['physical_representatives']]
        assert indices==entry['physical_indices']
        aliases={}
        for i in indices:
            assert i not in membership;membership[i]=entry
            if i in anchors:
                name,value=anchors[i]
                current=aliases.setdefault(name,dict(words=value['output_words'],witnesses=[]))
                assert current['words']==value['output_words'];current['witnesses'].append(i)
        assert aliases==entry['legacy_aliases'] and len(aliases)<=1
        for alias in aliases:
            assert alias not in legacy_aliases;legacy_aliases[alias]=entry['output_id']
        if entry['output_id'].startswith('GQ13_'):
            assert entry['output_id'] in aliases and entry['canonicalization']=='line-product-graph-v2'
            assert entry['output_words']==aliases[entry['output_id']]['words']
        else:
            assert entry['output_id']=='FQ13L29-'+label
            if label.startswith('bounded-'):
                assert entry['canonicalization']=='finite-sector-bounded-v1'
                assert entry['output_words']==sectors[label]['physical_representatives'][0]['coefficient_words']
            else:
                assert label.startswith('singleton-') and len(indices)==1
                assert entry['canonicalization']=='finite-sector-singleton-v1'
                assert entry['output_words']==physical_words(raw[indices[0]]['logical_rows'])
        assert entry['output_id'] not in names;names.add(entry['output_id'])
    assert len(membership)==148
    registry_path=D2/'verification/intrinsic_normalization/through27-translation.json';registry=read(registry_path)
    assert sha(registry_path)==identity['lower_legacy_registry_sha256'] and registry['status']=='PASS'
    lower=identity['lower_intrinsic'];assert set(map(int,lower))==set(range(158))-set(membership)
    assert len(receipt['candidates'])==158 and set(map(int,receipt['basis_witnesses']))==set(range(158))
    for i,(original,candidate) in enumerate(zip(raw,receipt['candidates'],strict=True)):
        target=membership.get(i,lower.get(str(i)));assert target is not None
        assert all(candidate[k]==v for k,v in original.items() if k!='kind') and candidate['kind']=='candidate'
        assert all(candidate[k]==target[k] for k in ('output_id','output_words','canonicalization'))
        if i not in membership:
            name=target['output_id'];assert name in registry['classes'] and name.startswith('GQ'+str(original['intrinsic_k'])+'_')
            assert name=='GQ'+str(original['intrinsic_k'])+'_'+''.join(f'{w:016x}' for w in target['output_words'])
            assert target['canonicalization']==('pairing-product-graph-v1' if original['intrinsic_k']<=11 else 'line-product-graph-v2')
        REPLAY.replay_basis(original,receipt['basis_witnesses'][str(i)],original['intrinsic_k'],candidate['output_words'])
        REPLAY.replay_schedule(original,candidate)
    return dict(schema='d2-unit-high-verification-v1',status='PASS',manifest_sha256=sha(manifest_path),receipt_sha256=sha(receipt_path),
        domain_sha256=sha(domain_path),task_index=index,maximum_identity_scope_length=29,physical_candidates=158,
        intrinsic13_classes=135,lower_intrinsic_candidates=10,legacy_primary_classes=sum(name.startswith('GQ') for name in names),
        finite_sector_primary_classes=sum(name.startswith('FQ') for name in names),legacy_aliases=legacy_aliases,
        verifier_sha256=sha(Path(__file__)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('receipt',type=Path);p.add_argument('domain',type=Path)
    p.add_argument('--identity-sha256',required=True);p.add_argument('--parent-identity',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();assert not a.output.exists()
    result=verify(a.manifest,a.receipt,a.domain,a.identity_sha256,a.parent_identity)
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='legacy_aliases'}))


if __name__=='__main__':main()
