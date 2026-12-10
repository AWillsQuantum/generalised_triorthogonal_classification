"""Old-native comparison and independent physical/basis controls. No production edits."""
import argparse,hashlib,json,os,pathlib,random,struct,subprocess,time
import codec
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=pathlib.Path,required=True);ap.add_argument('--pilot',type=int,default=1024);a=ap.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs')
    worker=H/'build-v2/worker';original=D/'verification/intrinsic_normalization/normalize'
    cases=[];source={};rgen=random.Random(427921)
    pilot=D/'baseline/projective_compact/pilot-q11-1024';source[str(pilot/'contract.json')]=sha(pilot/'contract.json')
    rows=[json.loads(line)['flag']['logical_rows'] for line in (pilot/'decoded.jsonl').read_text().splitlines()][:a.pilot]
    assert b''.join(struct.pack('>11I',*r) for r in rows)==(pilot/'logical-u32be.bin').read_bytes()[:len(rows)*44]
    cases.append(('real30',30,11,rows))
    p=D/'verification/unit_mid/output/fallback-q11-targets.json';source[str(p)]=sha(p)
    rows=[x['raw']['logical_rows'] for x in json.loads(p.read_bytes())['records']]
    cases.append(('real28unsupported',28,11,rows))
    for k in range(4,8):
        p=D/f'baseline/projective_descent/validation/n16/q{k:02d}-ledger.jsonl';source[str(p)]=sha(p)
        rows=[json.loads(line)['logical_rows'] for line in p.read_text().splitlines()]
        # Include invertible random basis changes and addition of the unit check.
        changed=[]
        for rows0 in rows:
            r=rows0[:]
            for _ in range(30):
                i,j=rgen.sample(range(k),2);r[i]^=r[j]
            for i in range(k):
                if rgen.getrandbits(1):r[i]^=65535
            changed.append(r)
        cases.append((f'n16k{k}',16,k,rows+changed))
    report=[];total=0;statuses={0:0,1:0,2:0}
    for name,n,k,rows in cases:
        inp=out/(name+'.bin');dest=out/(name+'.fixed')
        inp.write_bytes(b''.join(struct.pack('>'+str(k)+'I',*r) for r in rows))
        begin=time.monotonic();p=subprocess.run([str(worker),str(n),str(k),'0',str(len(rows)),str(inp),str(dest)],env=env,text=True,capture_output=True,timeout=900,check=True);elapsed=time.monotonic()-begin
        stats=json.loads(p.stdout);records=list(codec.read(dest,(n,k,0,len(rows))))
        native_input=''.join(str(k)+' '+' '.join(map(str,codec.words(r)))+'\n' for r,rec in zip(rows,records) if rec['status'])
        begin=time.monotonic();old=subprocess.run([str(original)],input=native_input,env=env,text=True,capture_output=True,timeout=900,check=True);old_elapsed=time.monotonic()-begin
        expected=iter(map(json.loads,old.stdout.splitlines()))
        for r,rec in zip(rows,records):
            codec.replay(n,k,r,rec);statuses[rec['status']]+=1;total+=1
            if rec['status']:
                old=next(expected);assert old['bounded']==(rec['status']==1)
                for field in ('initial_points','primal_points','colors','refinements'):assert old[field]==rec[field],field
                if old['bounded']:assert (old['words'],old['basis'])==(rec['words'],rec['basis'])
        assert next(expected,None) is None
        report.append(dict(name=name,n=n,k=k,records=len(rows),native_seconds=elapsed,old_seconds=old_elapsed,summary=stats,input_sha256=sha(inp),output_sha256=sha(dest)))
        print(json.dumps(report[-1]),flush=True)
    audit=dict(schema='d2-unit-native-normalization-controls-v1',status='PASS',records=total,statuses=statuses,cases=report,sources={str(p):sha(p) for p in (H/'worker.cpp',H/'normalize_pinned.cpp',H/'codec.py',H/'test.py',worker,worker.with_suffix('.build.json'),original)},inputs=source)
    (out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
if __name__=='__main__':main()
