"""Independently replay split provenance, exact bytes, and physical tensors."""
import argparse, hashlib, json, pathlib, struct, subprocess
H = pathlib.Path(__file__).resolve().parent
D2 = H.parents[1]
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--receipt',type=pathlib.Path,required=True)
    p.add_argument('--receipt-sha256',required=True)
    p.add_argument('--output',type=pathlib.Path,required=True)
    a=p.parse_args();assert sha(a.receipt)==a.receipt_sha256
    r=read(a.receipt);campaign=a.receipt.parent.parent
    identity=read(campaign/'identity.json')
    assert sha(campaign/'identity.json')==r['inputs']['identity_sha256']
    plan_path=campaign.parent/'plan.json';assert sha(plan_path)==identity['plan_sha256']
    plan=read(plan_path);rid=r['inputs']['range_id']
    assert type(rid)is int and 0<=rid<len(plan['ranges'])
    assert r['inputs']['range']==plan['ranges'][rid]
    split=r['split_recovery'];folder=(campaign/split['evidence_relative_to_campaign']).resolve()
    assert folder.parent==campaign.parent.resolve() and folder.name.startswith('split-recovery-')
    assert sha(folder/'identity.json')==split['recovery_identity_sha256']
    assert sha(folder/'recombination.json')==split['proof_sha256']
    si=read(folder/'identity.json');proof=read(folder/'recombination.json')
    assert si['original_claim']==proof['original_claim']==r['inputs']
    assert si['original_sources']==identity['sources'] and si['native']==identity['native']
    assert si['plan_sha256']==identity['plan_sha256'] and si['input_sha256']==identity['input_sha256']
    assert si['controller_sha256']==proof['controller_sha256']==split['controller_sha256']==sha(H/'split_interval.py')
    assert proof['status']=='PASS' and proof['recovery_identity_sha256']==split['recovery_identity_sha256']
    n,k=r['independent_replay']['n'],r['independent_replay']['k'];interval=r['inputs']['range']
    assert (n,k)==(plan['n'],plan['k'])==(30,11)
    header=lambda first,count:struct.pack('>8sIIQQII24s',b'D2UNO11\0',n,k,first,count,1,80,bytes(24))
    joined=bytearray(header(interval['first'],interval['count']));first=interval['first']
    counts={f:0 for f in ('count','bounded','unsupported','zero','intrinsic_less_than_physical')}
    raw=D2/'data/unit30-q11-complete/q11-logical-u32be.bin'
    assert raw.stat().st_size==plan['records']*4*k
    assert len(si['subranges'])==len(proof['subreceipts'])
    with raw.open('rb') as physical:
        physical.seek(interval['first']*4*k)
        assert hashlib.sha256(physical.read(interval['count']*4*k)).hexdigest()==interval['sha256']
        for i,(sub,pin) in enumerate(zip(si['subranges'],proof['subreceipts'])):
            assert sub['first']==first and sub['count']>0 and pin['subrange_id']==i
            rp=folder/f'sub-{i:06}.json';bp=rp.with_suffix('.bin')
            assert sha(rp)==pin['sha256'];v=read(rp)
            assert v['inputs']==dict(recovery_identity_sha256=split['recovery_identity_sha256'],subrange_id=i,range=sub)
            assert sha(bp)==v['data_sha256'];data=bp.read_bytes()
            assert len(data)==64+80*sub['count'] and data[:64]==header(first,sub['count'])
            for j in range(sub['count']):
                assert struct.unpack_from('>Q',data,64+80*j)[0]==first+j
            physical.seek(first*4*k);payload=physical.read(sub['count']*4*k)
            assert len(payload)==sub['count']*4*k and hashlib.sha256(payload).hexdigest()==sub['sha256']
            replay=v['independent_replay'];assert replay['status']=='PASS'
            assert tuple(replay[f]for f in ('n','k','first','count'))==(n,k,first,sub['count'])
            for f in counts:counts[f]+=replay[f]
            joined.extend(data[64:]);first+=sub['count']
    assert first==interval['first']+interval['count']
    assert joined==a.receipt.with_suffix('.bin').read_bytes()
    assert hashlib.sha256(joined).hexdigest()==r['data_sha256']==proof['data_sha256']
    assert all(r['independent_replay'][f]==value for f,value in counts.items())
    checker=H/'build-v2/audit'
    cb=read(checker.with_suffix('.build.json'))
    assert cb['binary_sha256']==sha(checker)
    assert cb['inputs']['sources']=={f:identity['sources'][f]for f in ('audit.cpp','build_audit.py')}
    actual=json.loads(subprocess.check_output([str(checker),str(raw),str(a.receipt.with_suffix('.bin'))],text=True,timeout=120))
    assert actual==r['independent_replay']==proof['independent_full_interval_replay']
    result=dict(schema='d2-unit11-split-independent-byte-physical-audit-v1',status='PASS',
        receipt_sha256=a.receipt_sha256,split_proof_sha256=split['proof_sha256'],
        controller_sha256=split['controller_sha256'],auditor_sha256=sha(pathlib.Path(__file__)),
        checker_sha256=sha(checker),checker_build_sha256=sha(checker.with_suffix('.build.json')),
        subranges=len(si['subranges']),range_id=r['inputs']['range_id'],independent_replay=actual)
    assert not a.output.exists();a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
if __name__=='__main__':main()
