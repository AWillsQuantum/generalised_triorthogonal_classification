"""Independently replay all known graph outputs and seal measured packing evidence."""
import argparse,importlib.util,json
from pathlib import Path
from prepare import HERE,D2,NATIVE,read,sha,save

# Authority is supplied explicitly; the reviewed runtime closure is checked below.

def audit(stage,pin,results,output):
    assert sha(stage/'manifest.json')==pin;m=read(stage/'manifest.json')
    for name,want in m['files'].items():assert sha(stage/name)==want
    review=read(HERE/'kernel-source-review.json');assert review['status']=='PASS'
    for name,want in review['sources'].items():assert sha(HERE/name)==want
    assert m['files']['runner.py']==review['sources']['runner.py']and m['files']['bound_exec.py']==review['sources']['bound_exec.py']
    spec=importlib.util.spec_from_file_location('bench_codec',stage/'codec.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
    source=read(stage/'queries.json');assert source['purpose']=='known-output-resource-benchmark'and source['complete_physical_domain']is False
    assert len(source['queries'])==96
    control=read(results/'controls/audit.json');assert control['status']=='PASS'and control['manifest_sha256']==pin and control['control_sha256']==sha(HERE/'control.py')
    expected_success={'two_real_anchors','exact_resume','successful-child-cleanup'}
    assert len(control['cases'])==10
    for name,record in control['cases'].items():assert(record['returncode']==0)==(name in expected_success)
    assert control['cases']['successful-child-cleanup']['child_dead']and control['cases']['timeout-child-cleanup']['child_dead']
    complete=read(results/'benchmark/complete.json');assert complete['status']=='PASS'and complete['schema']=='d2-q11-graph-farm-completion-v2'
    assert complete['manifest_sha256']==pin and complete['purpose']==source['purpose']and complete['queries']==96 and complete['complete_physical_domain']is False
    assert [p['workers']for p in complete['phases']]==[32,96]
    measured=[]
    for phase in complete['phases']:
        path=results/'benchmark'/phase['file'];assert sha(path)==phase['sha256'];report=read(path)
        assert report['schema']=='d2-q11-positive-graph-farm-results-v2'and report['status']=='PASS'and report['manifest_sha256']==pin
        assert report['queries_sha256']==m['files']['queries.json']and report['fresh_queries']==96 and report['reused_queries']==0
        assert report['complete_physical_domain']is False and report['complete_for_selected_queries']is True
        assert report['maximum_live_native']==report['workers']==phase['workers']and report['memory_mib']==4096
        assert report['total_memory_mib']==393216 and 0<report['seconds']<=1080
        assert len(report['records'])==96
        for i,(query,record)in enumerate(zip(source['queries'],report['records'],strict=True)):
            assert query['query_id']==i and record['schema']=='d2-q11-positive-graph-result-v2'and record['manifest_sha256']==pin and record['query']==query
            assert read(path.parent/('%06d.json'%i))==record
            assert record['native_worker_sha256']==m['files'][NATIVE]and record['native_build_sha256']==m['files'][NATIVE+'.build.json']
            rows=query['rows'];c.replay(30,11,rows,dict(status=2,intrinsic=11));assert c.words(rows)==query['words']
            graph=record['graph'];assert graph['intrinsic_k']==11 and graph['canonicalization']=='pairing-product-graph-v1'
            basis=graph['witness']['basis_in_logical_rows'];assert len(basis)==11 and all(0<b<2048 for b in basis)and c.rank(basis)==11
            assert c.words(c.transform(rows,basis))==graph['output_words']==query['expected_words']
        measured.append(dict(workers=report['workers'],seconds=report['seconds'],queries_per_second=96/report['seconds'],sampled_peak_resident_mib=report['sampled_peak_resident_mib'],maximum_live_native=report['maximum_live_native'],sha256=sha(path)))
    value=dict(schema='d2-q11-graph-farm-packing-qualification-v2',status='PASS',manifest_sha256=pin,maximum_qualified_workers=96,per_worker_memory_mib=4096,aggregate_memory_mib=393216,
               exact_replayed_native_results=192,known_original_classes=73,all_original_ids_preserved=True,complete_physical_domain=False,measurements=measured,
               speedup_96_over_32=measured[0]['seconds']/measured[1]['seconds'],completion_sha256=sha(results/'benchmark/complete.json'),linux_fault_controls_sha256=sha(results/'controls/audit.json'),
               source_review_sha256=sha(HERE/'kernel-source-review.json'),verifier_sha256=sha(Path(__file__)),scope='Measured Linux resource qualification on known tensors only. Fresh regular production remains finite positive work with unchanged final independent replay.')
    save(output,value);return value

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=Path);p.add_argument('manifest_sha256');p.add_argument('results',type=Path);p.add_argument('output',type=Path);a=p.parse_args();print(json.dumps(audit(a.package,a.manifest_sha256,a.results,a.output)),flush=True)
