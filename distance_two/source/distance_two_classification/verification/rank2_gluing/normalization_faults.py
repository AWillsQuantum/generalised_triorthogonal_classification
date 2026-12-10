"""Small derived fixtures exercise the collector's coherent-tamper rejection."""
import copy, hashlib, json, pathlib, shutil, subprocess, sys

D=pathlib.Path(__file__).resolve().parents[2]
H=D/'baseline/rank2_gluing/normalization'
OUT=D/'verification/rank2_gluing/normalization-fault-controls'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def enc(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(p,v):p.write_bytes(enc(v))
def chain(folder,identity,answers):
    save(folder/'inputs.json',identity)
    data=folder/'chunks/000000000.jsonl';data.write_bytes(b''.join(enc(x)for x in answers))
    receipt=read(data.with_suffix('.receipt.json'));receipt['inputs']['identity_sha256']=sha(folder/'inputs.json');receipt['data_sha256']=sha(data);save(data.with_suffix('.receipt.json'),receipt)
    top=read(folder/'receipt.json');top['identity']=identity;top['output_sha256']=sha(data);top['chunks'][0]['data_sha256']=sha(data);top['chunks'][0]['receipt_sha256']=sha(data.with_suffix('.receipt.json'));save(folder/'receipt.json',top);(folder/'answers.jsonl').write_bytes(data.read_bytes())
def main():
    assert __debug__ and not OUT.exists();OUT.mkdir()
    source=D/'staging/rank2-normalization-7a5ef18a0f38c3ae';corpus=D/'staging/rank2-normalization-input-4b63edc1c0c75def';tag='n30-r2-df1ea4e7a81b4e0a-k12-p000';original=D/'results/engaging/rank2-normalization-7a5ef18a0f38c3ae-rank2-normalization-input-4b63edc1c0c75def'/tag
    manifest=read(corpus/'manifest.json');part=manifest['parts'][tag];level=part['level'];h=part['check_space_id'];assert part['records']==1
    manifest['parts']={tag:part};manifest['levels']={level:manifest['levels'][level]};manifest['physical_records']=1;manifest['check_spaces']=[h];manifest['independent_raw_audits']={p:s for p,s in manifest['independent_raw_audits'].items()if read(D/p)['check_space_id']==h}
    fixture=OUT/'fixture';inp=fixture/'input';cache=fixture/'results'/tag;inp.mkdir(parents=True);shutil.copytree(original,cache);shutil.copy2(corpus/part['file'],inp/part['file']);save(inp/'manifest.json',manifest)
    identity=read(cache/'inputs.json');identity['manifest_sha256']=sha(inp/'manifest.json');answers=[json.loads(x)for x in(cache/'answers.jsonl').open()];chain(cache,identity,answers)
    cases=['valid','wrong-output-index','wrong-normal-basis','wrong-normal-word','wrong-native-identity','changed-source-input','missing-chunk','wrong-native-padding']
    results=[]
    for name in cases:
        folder=OUT/name;shutil.copytree(fixture,folder);inp=folder/'input';cache=folder/'results'/tag;identity=read(cache/'inputs.json');answers=[json.loads(x)for x in(cache/'answers.jsonl').open()]
        if name=='wrong-output-index':answers[0]['index']+=1;chain(cache,identity,answers)
        elif name=='wrong-normal-basis':answers[0]['normalization']['basis'][0]=0;chain(cache,identity,answers)
        elif name=='wrong-normal-word':answers[0]['normalization']['words'][0]^=1;chain(cache,identity,answers)
        elif name=='wrong-native-identity':identity['worker_sha256']='0'*64;chain(cache,identity,answers)
        elif name=='changed-source-input':
            record=read(inp/part['file']);record['raw']['logical_rows'][0]^=1;save(inp/part['file'],record);m=read(inp/'manifest.json');m['parts'][tag]['sha256']=sha(inp/part['file']);save(inp/'manifest.json',m)
        elif name=='missing-chunk':(cache/'chunks/000000000.receipt.json').unlink()
        elif name=='wrong-native-padding':answers[0]['normalization']['words'][-1]|=1<<63;chain(cache,identity,answers)
        command=[sys.executable,'-B',str(H/'collect.py'),str(inp),str(folder/'output'),'--input-sha256',sha(inp/'manifest.json'),'--source',str(source),'--source-sha256',sha(source/'manifest.json'),'--results',str(folder/'results'),'--builds',str(D/'verification/intrinsic_normalization/build-engaging/normalize.build.json')]
        result=subprocess.run(command,capture_output=True,text=True,timeout=60)
        (folder/'stdout.txt').write_text(result.stdout);(folder/'stderr.txt').write_text(result.stderr)
        assert(result.returncode==0)==(name=='valid'),(name,result.stderr)
        assert(folder/'output/audit.json').exists()==(name=='valid')
        results.append(dict(case=name,expected_success=name=='valid',returncode=result.returncode,stderr_sha256=sha(folder/'stderr.txt')))
    report=dict(status='PASS',cases=results,producer_source_sha256={p.name:sha(p)for p in(H/'collect.py',H/'replay.cpp',H/'replay')},fixture_scope='One unchanged actual n30/r2/k12 physical candidate and actual native answer, re-bound to a small test-only corpus; fixture receipts are not production coverage.',source_sha256=sha(pathlib.Path(__file__).resolve()))
    save(OUT/'audit.json',report);print(json.dumps(report))
if __name__=='__main__':main()
