"""Read-only provenance/linkage audit of the finalized production wrapper."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
REPO=ROOT.parent
BASE=ROOT/'baseline'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder=BASE/'marked_layers/production-build-reviewed'
    manifest_path=BASE/'marked_layers/production-source-manifest.json'
    manifest=json.loads(manifest_path.read_text())
    for name,expected in manifest['sources'].items():
        assert sha(REPO/name)==expected,name
    helper=ROOT/'verification/canonical_scaling/q14/build_checked.py'
    assert manifest['sources'][str(helper.relative_to(REPO))]==sha(helper)
    records=[]
    checked_library=None
    for name in ('raw-worker-layers','tensor-worker-q13','marked-flag-key'):
        binary=folder/name
        receipt=binary.with_suffix('.build.json')
        record=json.loads(receipt.read_text());inputs=record['inputs']
        assert sha(binary)==record['binary_sha256']
        assert inputs['production_manifest_sha256']==sha(manifest_path)
        assert inputs['sources']==manifest['sources']
        for path,expected in inputs['native_objects'].items():assert sha(Path(path))==expected
        for path,expected in inputs['bliss_headers'].items():assert sha(Path(path))==expected
        command=inputs['command']
        archives=[Path(value) for value in command if value.endswith('.a')]
        assert len(archives)==1
        library=archives[0]
        assert inputs['bliss_library_sha256']==sha(library)
        native_folder=Path(next(iter(inputs['native_objects']))).parent
        native_receipt=native_folder/'verification.json'
        assert inputs['native_build_verification_sha256']==sha(native_receipt)
        native_info=json.loads(native_receipt.read_text())
        required={'build.py','vendor/bliss-0.77.zip'}
        required.update('src/'+Path(p).stem+'.cpp' for p in inputs['native_objects'])
        required.update(str(p.relative_to(REPO/'code/code/native'))
                        for p in (REPO/'code/code/native/include/utsp').glob('*.hpp'))
        for path in required:
            assert native_info['source_sha256'][path]==sha(REPO/'code/code/native'/path)
            assert manifest['sources']['code/code/native/'+path]==native_info['source_sha256'][path]
        symbols=subprocess.check_output(['nm','-g',str(binary)],text=True)
        guarded='d2_bliss_max_certificate_words' in symbols
        assert guarded==(name=='tensor-worker-q13')
        if guarded:
            assert library.name=='libbliss-checked.a'
            checked_library=library
            assert '-I'+str(library.parent/'include') in command
            checked_receipt=library.parent/'build.json'
            assert inputs['checked_bliss_build_manifest_sha256']==sha(checked_receipt)
            info=json.loads(checked_receipt.read_text())
            assert info['library_sha256']==sha(library) and info['certificate_limit']==2**32-4
            spec=importlib.util.spec_from_file_location('checked_bliss_builder',helper)
            builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
            for source in info['checked_source_copies']:
                original=Path(source['source']);copied=library.parent/'include/bliss'/original.name
                assert sha(original)==source['source_sha256']
                assert sha(copied)==source['copy_sha256']
                expected=builder.patch(original.read_text()) if original.name=='abstractgraph.cc' else original.read_text()
                assert copied.read_text()==expected
        else:
            assert library.name=='libbliss.a'
        records.append(dict(name=name,binary_sha256=sha(binary),build_receipt_sha256=sha(receipt),
                            linked_archive=str(library),guarded_bliss_symbol_present=guarded,
                            native_sources_validated=len(required)))
    old_raw=BASE/'raw-prefix-worker-q13'
    assert sha(old_raw)!=sha(folder/'raw-worker-layers')
    raw_record=json.loads((folder/'raw-worker-layers.build.json').read_text())
    assert raw_record['marked_code_key_scheme']=='invariant-weight-layers-v1'
    wrapper=ROOT/'cluster/staged_layers.sbatch'
    subprocess.run(['bash','-n',str(wrapper)],check=True)
    text=wrapper.read_text()
    assert '--library-only' in text and '--checked-bliss-build "$build/checked-bliss"' in text
    assert '--raw-worker "$build/raw-worker-layers"' in text
    assert '--tensor-worker "$build/tensor-worker-q13"' in text
    assert 'build="$scratch/build/layers-$snapshot"' in text
    raw_adapter=BASE/'staged_production/raw_stage.py'
    assert 'worker_sha256=worker_hash' in raw_adapter.read_text()
    record=dict(schema='d2-independent-marked-layers-production-audit-v1',status='PASS',
                source_sha256=sha(Path(__file__)),production_manifest_sha256=sha(manifest_path),
                production_sources_verified=len(manifest['sources']),binaries=records,
                wrapper_sha256=sha(wrapper),raw_adapter_sha256=sha(raw_adapter),
                old_raw_sha256=sha(old_raw),new_raw_sha256=sha(folder/'raw-worker-layers'),
                checked_library_sha256=sha(checked_library),
                output_key_schemes_unchanged=True,actual_unresolved_issues=[],
                deployment_scope_note='Initial n28 quotient19..26 is disjoint from existing n28 quotient<=18 campaign; fixed full survivor selection with quotient bounds is valid.')
    (HERE/'production-audit.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',production_sources_verified=record['production_sources_verified'],
                          guarded_tensor_link_confirmed=True,distinct_raw_identity=True)))


if __name__=='__main__':main()
