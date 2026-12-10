"""Scientific equality, checkpoint integrity and process-tree recovery controls."""
import hashlib,json,os
from pathlib import Path
import shutil,signal,subprocess,sys,time
import zstandard

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
PIN='6dd9531222dd5d1c2428bbe5bc3d3488a2d462495c49825badc8ca65d822b388'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd,good=True):
    x=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
    assert (x.returncode==0)==good,(cmd,x.stdout,x.stderr)
    return x
def dead(pid):
    result=subprocess.run(['ps','-p',str(pid),'-o','state='],capture_output=True,text=True)
    return not result.stdout.strip()or result.stdout.strip().startswith('Z')


def main():
    out=HERE/'validation/final-v1';out.mkdir(parents=True,exist_ok=False)
    producer=BASE/'baseline/projective_descent';parent=producer/'validation/n16/q07-ledger.jsonl'
    audit=BASE/'verification/selfdual_descent/projective-chain16-q6-audit.json';index=out/'index.json';worker=producer/'build/worker'
    run([sys.executable,'-B',str(HERE/'index.py'),str(parent),str(index),'--producer',str(producer),
         '--producer-manifest-sha256',PIN,'--validator',str(BASE/'baseline/projective_disk/build/physical'),
         '--validator-source',str(BASE/'baseline/projective_disk'),'--chunk','1','--parent-audit',str(audit),'--parent-audit-sha256',sha(audit)])
    campaign=out/'campaign'
    def command(root,shard=0,idx=index,binary=worker):
        return [sys.executable,'-B',str(HERE/'run.py'),str(idx),str(parent),str(root),'--expected-index-sha256',sha(idx),
                '--producer',str(producer),'--producer-manifest-sha256',PIN,'--worker',str(binary),
                '--workers','2','--shards','2','--shard',str(shard),'--seconds','20']
    processes=[subprocess.Popen(command(campaign,i),stdout=subprocess.PIPE,stderr=subprocess.PIPE)for i in range(2)]
    for process in processes:
        stdout,stderr=process.communicate(timeout=30);assert process.returncode==0,(stdout,stderr)
    data=json.loads(index.read_bytes());ledger=[json.loads(x)for x in parent.read_bytes().splitlines()];union={};native_equality=[]
    for entry in data['ranges']:
        target=campaign/'q06-parts-zstd'/f"{entry['start']:09d}-{entry['count']:05d}.jsonl.zst";rp=target.with_suffix('.receipt.json')
        receipt=json.loads(rp.read_bytes());body=zstandard.ZstdDecompressor().decompress(target.read_bytes(),max_output_size=receipt['storage']['raw_bytes'])
        payload=''.join(' '.join(map(str,x['logical_rows']))+'\n'for x in ledger[entry['start']:entry['start']+entry['count']])
        original=subprocess.run([str(worker),'down','16','7','65535'],input=payload.encode(),capture_output=True,check=True,timeout=10).stdout
        assert body==original;native_equality.append(hashlib.sha256(body).hexdigest())
        for line in body.splitlines()[:-1]:
            row=json.loads(line);union.setdefault(tuple(row['key']),row)
    expected=[json.loads(x)for x in (producer/'validation/n16/q06-ledger.jsonl').read_bytes().splitlines()]
    assert [union[k]for k in sorted(union)]==expected
    before={str(x.relative_to(campaign)):sha(x)for x in campaign.glob('q06-parts-zstd/*')}
    for i in range(2):
        result=run(command(campaign,i));assert '"reused": true'in result.stdout
    assert before=={str(x.relative_to(campaign)):sha(x)for x in campaign.glob('q06-parts-zstd/*')}
    faults=[]
    for kind in ['compressed','native_hash','source_binding','input_binding']:
        target=out/kind;shutil.copytree(campaign,target);artifact=next((target/'q06-parts-zstd').glob('000000000-*.zst'));rp=artifact.with_suffix('.receipt.json')
        if kind=='compressed':
            b=bytearray(artifact.read_bytes());b[-1]^=1;artifact.write_bytes(b)
        else:
            r=json.loads(rp.read_bytes())
            if kind=='native_hash':r['native']['output_sha256']='0'*64
            elif kind=='source_binding':r['storage_source_sha256']='0'*64
            else:r['native']['inputs']['count']+=1
            rp.write_text(json.dumps(r))
        run(command(target),False);faults.append(kind)
    badindex=out/'gap-index.json';wrong=json.loads(index.read_bytes());wrong['ranges'][1]['start']+=1;badindex.write_text(json.dumps(wrong));run(command(out/'gap',idx=badindex),False);faults.append('index_gap')
    fakebinary=out/'changed-worker';shutil.copy2(worker,fakebinary);fakebinary.write_bytes(fakebinary.read_bytes()+b'X');shutil.copy2(worker.with_suffix('.build.json'),fakebinary.with_suffix('.build.json'));run(command(out/'binary',binary=fakebinary),False);faults.append('binary_hash')
    # Exercise only the storage process wrapper with a deliberately hostile
    # local fixture. Its bytes can never enter a scientific native campaign.
    fixture=out/'fixture.json';entry=data['ranges'][0];first=campaign/'q06-parts-zstd/000000000-00001.jsonl.zst'
    receipt=json.loads(first.with_suffix('.receipt.json').read_bytes());payload=' '.join(map(str,ledger[0]['logical_rows']))+'\n'
    fixture.write_text(json.dumps(dict(entry=entry,inputs=receipt['native']['inputs'],payload=payload)))
    harness=out/'fault_harness.py'
    harness.write_text('import json,sys,time\nfrom pathlib import Path\nsys.path.insert(0,'+repr(str(HERE))+')\nfrom common import load_producer\nfrom storage import produce\nold=load_producer(Path('+repr(str(producer))+'),'+repr(PIN)+');old.process_control.install_handlers()\nx=json.loads(Path('+repr(str(fixture))+').read_bytes())\nproduce(old,Path(sys.argv[1]),x["payload"].encode(),x["inputs"],x["entry"],16,6,Path(sys.argv[2]),time.monotonic()+float(sys.argv[3]))\n')
    process_faults=[]
    for mode in ['native_deadline','parent_sigterm']:
        folder=out/mode;folder.mkdir();pidfile=folder/'child.pid';fake=folder/'hostile.py';target=folder/'native.jsonl.zst'
        fake.write_text('#!'+sys.executable+'\nimport signal,subprocess,sys,time\nfrom pathlib import Path\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\np=subprocess.Popen([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(120)"])\nPath('+repr(str(pidfile))+').write_text(str(p.pid))\nprint("{}",flush=True)\ntime.sleep(120)\n');fake.chmod(0o700)
        driver=subprocess.Popen([sys.executable,'-B',str(harness),str(fake),str(target),'0.4'if mode=='native_deadline'else'10'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        limit=time.monotonic()+5
        while not pidfile.exists()and time.monotonic()<limit:time.sleep(.01)
        assert pidfile.exists();child=int(pidfile.read_text())
        if mode=='parent_sigterm':driver.send_signal(signal.SIGTERM)
        driver.communicate(timeout=5);assert driver.returncode and dead(child)
        assert not target.exists()and not target.with_suffix('.receipt.json').exists()
        run([sys.executable,'-B',str(harness),str(worker),str(target),'10'])
        recovered=json.loads(target.with_suffix('.receipt.json').read_bytes());assert recovered['native']['output_sha256']==receipt['native']['output_sha256']
        assert not list(folder.glob('.native.jsonl.zst.*'));process_faults.append(mode)
    result=dict(schema='d2-projective-compressed-validation-v1',status='PASS',sources={name:sha(HERE/name)for name in ['common.py','index.py','storage.py','run.py','validate.py']},
                native_byte_equality=native_equality,full_original_projective_rows=len(expected),resume_unchanged_artifacts=len(before),integrity_faults=faults,process_faults=process_faults,
                index_sha256=sha(index),native_build_sha256=sha(worker.with_suffix('.build.json')),parent_audit_sha256=sha(audit))
    (out/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)


if __name__=='__main__':main()
