"""Real native checkpoint transfer plus corruption, ownership and deadline controls."""
from pathlib import Path
import argparse,fcntl,hashlib,io,json,shutil,signal,subprocess,sys,tarfile,time
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path);a=parser.parse_args();a.output.mkdir()
    script=HERE/'checkpoint_transport.py';fixture=HERE/'transport-validation/final';source=fixture/'campaign'
    inventory=json.loads((fixture/'inventory.json').read_bytes());inventory['transport_source_sha256']=sha(script)
    ip=a.output/'inventory.json';ip.write_text(json.dumps(inventory,sort_keys=True,separators=(',',':'))+'\n');pin=sha(ip)
    archive=subprocess.run([sys.executable,'-B',str(script),'send',str(source),str(ip),'--expected-inventory-sha256',pin],capture_output=True,check=True).stdout
    results=[]
    def setup(name):
        p=a.output/name;p.mkdir();shutil.copyfile(source/'q11-parent-index.json',p/'q11-parent-index.json');shutil.copyfile(source/'campaign.json',p/'campaign.json');return p
    def command(p,seconds=15):return[sys.executable,'-B',str(script),'receive',str(p),str(ip),'--expected-inventory-sha256',pin,'--seconds',str(seconds)]
    def run(name,payload,success=False,prepare=None):
        p=setup(name)
        if prepare:prepare(p)
        r=subprocess.run(command(p),input=payload,capture_output=True,timeout=20)
        assert(r.returncode==0)==success,(name,r.stderr.decode());assert not list(p.glob('.transport-*'))
        results.append(dict(case=name,passed=True,returncode=r.returncode));return p
    target=run('genuine_range',archive,True)
    assert subprocess.run(command(target),input=archive,capture_output=True,timeout=20).returncode==0
    results.append(dict(case='unchanged_replay',passed=True))
    mutable=bytearray(archive)
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:')as tf:
        member=next(m for m in tf if m.name.endswith('.zst'));mutable[member.offset_data+100]^=1
    run('changed_compressed_bytes',bytes(mutable));run('truncated_archive',archive[:10000])
    def conflict(p):
        q=p/'q11-parts-zstd';q.mkdir();(q/'000000000-00512.jsonl.zst').write_bytes(b'preserve')
    p=run('destination_conflict',archive,prepare=conflict)
    assert(p/'q11-parts-zstd/000000000-00512.jsonl.zst').read_bytes()==b'preserve'
    for name,action in [('blocked_deadline','deadline'),('parent_sigterm','term')]:
        p=setup(name);process=subprocess.Popen(command(p,1 if action=='deadline'else 15),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE);time.sleep(.2)
        if action=='term':process.send_signal(signal.SIGTERM)
        code=process.wait(timeout=3);process.stdin.close()
        assert code!=0 and not list(p.glob('.transport-*'));results.append(dict(case=name,passed=True))
    p=setup('wrong_inventory_pin');bad=command(p);bad[bad.index('--expected-inventory-sha256')+1]='0'*64
    assert subprocess.run(bad,input=b'',capture_output=True).returncode!=0;results.append(dict(case='wrong_inventory_pin',passed=True))
    p=setup('native_lane_ownership')
    with(p/'lane-0000-of-0016.lock').open('a')as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert subprocess.run(command(p),input=b'',capture_output=True,timeout=3).returncode!=0
    assert not list(p.glob('.transport-*'));results.append(dict(case='native_lane_ownership',passed=True))
    report=dict(schema='d2-checkpoint-transport-runtime-audit-v1',status='PASS',source_sha256=sha(script),validation_source_sha256=sha(__file__),input_inventory_sha256=pin,actual_range_native_stdout_sha256=inventory['ranges'][0]['native_stdout_sha256'],tests=results,scope='Genuine 512-parent q11 native stream transport and faults only; no additional classification claim.')
    (a.output/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
