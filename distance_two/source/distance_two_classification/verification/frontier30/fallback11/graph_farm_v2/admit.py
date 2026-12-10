"""Replay finite graph-farm hints and seed an unchanged final fallback database.

Only complete individual positive checkpoints are useful. Missing query results
stay explicit; neither an empty slot nor a worker limit implies inequivalence.
Every new anchor still receives the original independent native graph replay.
"""
import argparse,hashlib,json,shutil,sqlite3,sys,tempfile
from contextlib import closing
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from resolve import BASIS,PRIOR,PRIOR_SHA,ROOT,ROWS,WORDS,image,moments,rank,read,sha,supported_indices

REFERENCE=ROOT/'staging/q11-graph-farm-v2-e1e8fee7484adcfa'
REFERENCE_PIN='e1e8fee7484adcfae7edc13a2300e2070adc721be21a86d99cdf9571c0545280'
NATIVE='tensor-worker-length31'

def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def checked_maps(stage,manifest_pin,folder):
    assert sha(REFERENCE/'manifest.json')==REFERENCE_PIN
    reference=read(REFERENCE/'manifest.json');manifest=read(stage/'manifest.json')
    assert sha(stage/'manifest.json')==manifest_pin and manifest['schema']=='d2-q11-positive-graph-farm-release-v2'
    assert set(manifest['files'])==set(reference['files'])
    for name,pin in manifest['files'].items():
        assert sha(stage/name)==pin
        if name!='queries.json':assert pin==reference['files'][name]
    assert manifest['original_native_release_sha256']==reference['original_native_release_sha256']
    assert read(stage/(NATIVE+'.build.json'))['binary_sha256']==manifest['files'][NATIVE]
    source=read(stage/'queries.json');assert source['schema']=='d2-q11-sparse-graph-queries-v2'
    assert source['purpose']=='fresh-positive-fallback-maps'and source['complete_physical_domain']is False
    spec=__import__('importlib.util',fromlist=['']).spec_from_file_location('farm_admit_codec',stage/'codec.py');codec=__import__('importlib.util',fromlist=['']).module_from_spec(spec);spec.loader.exec_module(codec)
    result={};files={};missing=[];accepted=0
    for i,query in enumerate(source['queries']):
        assert query['query_id']==i and query['source_bindings'];rows=query['rows'];codec.replay(30,11,rows,dict(status=2,intrinsic=11));assert moments(rows)==query['words']
        path=folder/('%06d.json'%i)
        if not path.exists():missing.append(i);continue
        record=read(path);files[path.name]=sha(path)
        assert record['schema']=='d2-q11-positive-graph-result-v2'and record['manifest_sha256']==manifest_pin and record['query']==query
        assert record['native_worker_sha256']==manifest['files'][NATIVE]and record['native_build_sha256']==manifest['files'][NATIVE+'.build.json']
        graph=record['graph'];assert graph['intrinsic_k']==11 and graph['canonicalization']=='pairing-product-graph-v1'
        basis=graph['witness']['basis_in_logical_rows'];assert len(basis)==11 and all(0<b<2048 for b in basis)and rank(basis)==11
        assert image(11,query['words'],basis)==graph['output_words']
        key=WORDS.pack(*query['words']);old=result.get(key)
        if old:assert old['output_words']==graph['output_words']
        else:result[key]=graph
        accepted+=1
    assert set(p.name for p in folder.glob('[0-9]'*6+'.json'))==set(files),'Unregistered or malformed query result'
    evidence=dict(schema='d2-q11-positive-graph-farm-admission-v2',status='PASS',manifest_sha256=manifest_pin,qualified_reference_manifest_sha256=REFERENCE_PIN,
                  queries_sha256=manifest['files']['queries.json'],query_count=len(source['queries']),accepted_queries=accepted,unresolved_query_ids=missing,
                  records_sha256=files,distinct_tensor_maps=len(result),importer_sha256=sha(Path(__file__)),
                  dependencies={str(p.relative_to(ROOT)):sha(p)for p in(HERE.parent/'resolve.py',ROOT/'verification/unit_mid/output/algebra.py')},
                  complete_physical_domain=False,scope='Positive hints only. Missing results assert nothing; every new output anchor remains subject to fresh final legacy graph replay.')
    return result,evidence

def augment(groups,groups_pin,physical,base,destination,stage,manifest_pin,folder):
    assert __debug__ and not destination.exists()and sha(PRIOR)==PRIOR_SHA
    proof=read(groups);assert sha(groups)==groups_pin and sha(physical)==proof['physical_ordinal_scope']['input_sha256']and physical.stat().st_size==ROWS.size*proof['records']
    maps,admission=checked_maps(stage,manifest_pin,folder);assert maps,'No completed positive maps to import'
    earlier=read(base/'warm-start.json');assert earlier['status']=='PASS'and earlier['target_groups_sha256']==groups_pin
    assert earlier['physical_sha256']==proof['physical_ordinal_scope']['input_sha256']and earlier['initial_database_sha256']==sha(base/'resolutions.sqlite')
    prior={WORDS.pack(*r['output_words'])for tag,r in read(PRIOR)['classes'].items()if tag.startswith('fallback-')};assert len(prior)==43
    count=matched=inserted=0
    with tempfile.TemporaryDirectory(dir=destination.parent)as tmp:
        work=Path(tmp)/'maps';work.mkdir();shutil.copyfile(base/'resolutions.sqlite',work/'resolutions.sqlite');shutil.copyfile(base/'warm-start.json',work/'earlier-warm-start.json')
        (work/'graph-farm-admission.json').write_bytes(packed(admission))
        with closing(sqlite3.connect(work/'resolutions.sqlite'))as db,db,physical.open('rb')as stream:
            for index in supported_indices(groups):
                count+=1;stream.seek(index*ROWS.size);rows=ROWS.unpack(stream.read(ROWS.size));raw=WORDS.pack(*moments(rows));graph=maps.get(raw)
                if graph is None:continue
                matched+=1;canonical=WORDS.pack(*graph['output_words']);basis=graph['witness']['basis_in_logical_rows']
                assert image(11,WORDS.unpack(raw),basis)==graph['output_words']and rank(basis)==11
                previous=db.execute('SELECT canonical FROM maps WHERE raw=?',(raw,)).fetchone()
                if previous:assert previous[0]==canonical
                else:db.execute('INSERT INTO maps VALUES(?,?,?,?)',(raw,canonical,BASIS.pack(*basis),'source_bound_portable_graph_farm_v2'));inserted+=1
                if canonical not in prior:
                    db.execute('INSERT INTO anchors VALUES(?,?,?) ON CONFLICT(canonical) DO UPDATE SET ordinal=excluded.ordinal,result=excluded.result WHERE excluded.ordinal<anchors.ordinal',(canonical,index,json.dumps(graph)))
            assert count==proof['unsupported'];total_maps=db.execute('SELECT count(*)FROM maps').fetchone()[0];total_anchors=db.execute('SELECT count(*)FROM anchors').fetchone()[0]
        receipt=dict(earlier,schema='d2-q11-positive-graph-warm-start-v2',exact_tensor_maps=total_maps,new_graph_anchors_for_frozen_replay=total_anchors,
                     initial_database_sha256=sha(work/'resolutions.sqlite'),earlier_receipt_sha256=sha(work/'earlier-warm-start.json'),
                     graph_farm_admission_sha256=sha(work/'graph-farm-admission.json'),direct_matching_ordinals=matched,direct_inserted_maps=inserted,direct_importer_sha256=sha(Path(__file__)))
        (work/'warm-start.json').write_bytes(packed(receipt));work.rename(destination)
    return receipt

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',type=Path);p.add_argument('manifest_sha256');p.add_argument('results',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();maps,evidence=checked_maps(a.stage,a.manifest_sha256,a.results);body=packed(evidence)
    if a.output.exists():assert a.output.read_bytes()==body
    else:a.output.write_bytes(body)
    print(json.dumps(dict(status='PASS',maps=len(maps),unresolved=len(evidence['unresolved_query_ids']),sha256=sha(a.output))),flush=True)
