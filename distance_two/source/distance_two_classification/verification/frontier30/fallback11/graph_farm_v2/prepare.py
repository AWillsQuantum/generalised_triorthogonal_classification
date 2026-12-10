"""Prepare immutable graph queries and a small portable positive-only release."""
import argparse, hashlib, importlib.util, json, shutil, tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
D2=HERE.parents[3]
OLD=D2/'staging/fallback11-graphs-5bd0cfa65661cb75'
OLD_PIN='5bd0cfa65661cb75f652e0d6d75de97b3d61ca5a4d19db595a86c5f8318298d2'
CERT_PIN='d65b19e656285aef25010f2834fdfa099fdea1d911317cfc3923224cdaebe0b5'
NATIVE='tensor-worker-length31'

def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(p):return json.loads(p.read_bytes())
def save(p,v):
    body=packed(v)
    if p.exists():assert p.read_bytes()==body
    else:p.write_bytes(body)
def codec():
    p=D2/'verification/unit_native_output/codec.py';s=importlib.util.spec_from_file_location('graph_farm_codec',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def benchmark(output):
    root=D2/'results/unit30-q11-cohort-a985d61b18e4e02b/fallback'
    cert=read(root/'resolution.json');assert cert['verifier_sha256']==CERT_PIN and cert['status']=='PASS'
    source=root/'fallback.jsonl';assert sha(source)==cert['records']['sha256']
    rows=[json.loads(line)for line in source.open()];assert len(rows)==73==cert['records']['classes']
    c=codec();tasks=[]
    for i in range(96):
        ordinal=i%len(rows);record=rows[ordinal];old=record['witness']['logical_rows']
        assert (record['intrinsic_k'],record['n'],record['r'],record['k'],record['d_Z'])==(11,30,1,11,2)
        c.replay(30,11,old,dict(status=2,intrinsic=11))
        assert c.words(c.transform(old,record['witness']['basis_in_logical_rows']))==record['output_words']
        change=[1<<j for j in range(11)]
        if i>=len(rows):
            for j in range(22):
                a=(j+i)%11;b=(3*j+2*i+1)%11
                if a!=b:change[a]^=change[b]
            change.reverse()
        assert c.rank(change)==11;physical=c.transform(old,change);c.replay(30,11,physical,dict(status=2,intrinsic=11))
        tasks.append(dict(query_id=i,rows=physical,words=c.words(physical),expected_words=record['output_words'],
                          source_bindings=dict(resolution_sha256=sha(root/'resolution.json'),records_sha256=sha(source),record_ordinal=ordinal,
                                               output_id=record['output_id'],basis_in_source_rows=change)))
    result=dict(schema='d2-q11-sparse-graph-queries-v2',purpose='known-output-resource-benchmark',complete_physical_domain=False,
                producer_sha256=sha(Path(__file__)),source_scope='All outputs already known and independently certified in the completed partial cohort; transformed repeats test resource packing only.',queries=tasks)
    output.parent.mkdir(parents=True,exist_ok=True);save(output,result);return output

def package(query):
    q=read(query);assert q['schema']=='d2-q11-sparse-graph-queries-v2'and q['complete_physical_domain']is False
    assert q['purpose']in('known-output-resource-benchmark','fresh-positive-fallback-maps')
    assert sha(OLD/'manifest.json')==OLD_PIN;old=read(OLD/'manifest.json')
    for name in (NATIVE,NATIVE+'.build.json','codec.py'):assert sha(OLD/name)==old[name]
    assert read(OLD/(NATIVE+'.build.json'))['binary_sha256']==old[NATIVE]
    files={NATIVE:OLD/NATIVE,NATIVE+'.build.json':OLD/(NATIVE+'.build.json'),'runner.py':HERE/'runner.py','bound_exec.py':HERE/'bound_exec.py',
           'codec.py':D2/'verification/unit_native_output/codec.py','process_control.py':D2/'baseline/staged_production/process_control.py','queries.json':query}
    assert sha(files['codec.py'])==old['codec.py']
    manifest=dict(schema='d2-q11-positive-graph-farm-release-v2',files={k:sha(p)for k,p in files.items()},
                  original_native_release_sha256=OLD_PIN,producer_sha256=sha(Path(__file__)),
                  scope='Immutable positive graph maps only; fresh finite regular batches and known-example diagnostic benchmarks use separate content-addressed query packages.')
    pin=hashlib.sha256(packed(manifest)).hexdigest();target=D2/'staging'/('q11-graph-farm-v2-'+pin[:16])
    if not target.exists():
        temp=Path(tempfile.mkdtemp(prefix='.q11-graph-farm-',dir=D2/'staging'))
        try:
            for name,p in files.items():shutil.copy2(p,temp/name)
            save(temp/'manifest.json',manifest);temp.rename(target)
        finally:
            if temp.exists():shutil.rmtree(temp)
    assert sha(target/'manifest.json')==pin
    for name,want in manifest['files'].items():assert sha(target/name)==want
    return dict(directory=str(target),manifest_sha256=pin,queries=len(q['queries']),purpose=q['purpose'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    b=s.add_parser('benchmark');b.add_argument('queries',type=Path)
    q=s.add_parser('package');q.add_argument('queries',type=Path)
    a=p.parse_args()
    if a.command=='benchmark':benchmark(a.queries)
    print(json.dumps(package(a.queries)),flush=True)
