"""Independent SQL/chunk/packet agreement for complete length32 and33 selections."""
import hashlib,json,sqlite3
from pathlib import Path

D2=Path(__file__).resolve().parents[2]
PINS={32:('73a7c959244a430c9e6ec75599f876ae5f5cb1317ac177f76e3397375840401e','585a5109be953218839471504a804e5814882a009c7354938e51df990437828e'),
      33:('3beef2b8fb66d9ec7ed543bc5ef812388741aa1da3b1e79d39babe2e8fc2047d','afa1a5e430a23b290a5518c38b9e4925a4da01ff2d1806bd90ecc014b8f1ce85')}
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())

def audit(n):
    index=D2/f'data/tasks{n}-indexed';proof=D2/f'data/proofs{n}-indexed';selected=D2/f'data/selected{n}-complete'
    assert (sha(index/'index.json'),sha(proof/'index.json'))==PINS[n]
    d=read(index/'index.json');p=read(proof/'index.json');s=read(selected/'publication.json')
    assert sha(index/'domain.sqlite')==d['database_sha256']
    assert sha(proof/'proofs.sqlite')==p['database_sha256']
    assert s['index_manifest_sha256']==p['index_manifest_sha256']==PINS[n][0]
    assert s['proof_manifest_sha256']==PINS[n][1]
    assert sha(selected/'groups.jsonl')==s['groups_sha256']
    dc=sqlite3.connect(f'file:{index}/domain.sqlite?mode=ro&immutable=1',uri=True)
    pc=sqlite3.connect(f'file:{proof}/proofs.sqlite?mode=ro&immutable=1',uri=True)
    metadata={k:json.loads(v) for k,v in dc.execute('SELECT name,value FROM metadata')}
    expected=[]
    for first,stop,mask in pc.execute('SELECT task_start,task_stop,retained_mask FROM proofs ORDER BY ordinal'):
        expected.extend(first+k for k in range(stop-first) if mask>>k&1)
    from_chunks=[];chunks=total=check_count=0
    for length,first,stop,path,receipt_sha,record_sha in pc.execute('SELECT * FROM chunks ORDER BY n,first_check'):
        receipt_path=Path(path);record_path=receipt_path.with_name(receipt_path.name.replace('.receipt.json','.json'))
        assert sha(receipt_path)==receipt_sha and sha(record_path)==record_sha
        receipt=read(receipt_path);records=read(record_path)
        assert len(records)==stop-first and length==n
        checks=dc.execute('SELECT ordinal,task_start,task_stop,body FROM checks WHERE n=? AND length_ordinal>=? AND length_ordinal<? ORDER BY length_ordinal',(length,first,stop))
        local=[];local_tasks=0
        for (ordinal,begin,end,body),record in zip(checks,records,strict=True):
            h=json.loads(body);assert record['check_space_id']==h['id']
            local.extend(begin+k-1 for k in record['retained_k']);local_tasks+=end-begin;check_count+=1
        assert len(local)==receipt['retained'] and local_tasks==receipt['task_count']
        from_chunks.extend(local);total+=local_tasks;chunks+=1
    assert from_chunks==expected and total==d['task_count'] and check_count==d['check_count']
    actual=[];groups=0;unsupported=[];task_packets=[]
    for line in (selected/'groups.jsonl').open():
        group=json.loads(line);ordinal=group['check_ordinal']
        first,stop,body=dc.execute('SELECT task_start,task_stop,body FROM checks WHERE ordinal=?',(ordinal,)).fetchone()
        check=json.loads(body);assert check==group['check_space']
        assert (first,stop)==(group['global_task_start'],group['global_task_stop'])
        mask,quotient=pc.execute('SELECT retained_mask,quotient_dimension FROM proofs WHERE ordinal=?',(ordinal,)).fetchone()
        ks=[k+1 for k in range(stop-first) if mask>>k&1]
        assert ks==group['retained_k'] and quotient==group['quotient_dimension']
        assert len(group['task_packets'])==len(ks)
        for k,packet in zip(ks,group['task_packets'],strict=True):
            task=dict(index=first+k-1,check_space_id=check['id'],n=n,r=check['r'],k=k,check_rows=check['check_rows'],supported=k<=d['supported_logical_dimension'])
            want=dict(schema='d2-bound-task-packet-v1',task=task,domain_sha256=d['scientific_domain_sha256'],index_manifest_sha256=PINS[n][0],database_sha256=d['database_sha256'],source=d['source'],complete_domain_task_count=d['task_count'])
            assert packet==want
            actual.append(task['index']);task_packets.append(packet)
            if not task['supported']:unsupported.append(task['index'])
        groups+=1
    assert actual==expected and len(actual)==p['selected_count']==s['retained_tasks']
    assert groups==s['retained_check_groups'] and unsupported==s['unsupported_retained_tasks']
    digest=hashlib.sha256(''.join(f'{i}\n' for i in actual).encode()).hexdigest()
    assert digest==s['ordered_retained_indices_sha256']
    if n==33:
        old=[packet for line in (D2/'data/cohort33-complete/groups.jsonl').open() for packet in json.loads(line)['task_packets']]
        assert old==task_packets
    dc.close();pc.close()
    return dict(n=n,passed=True,checks=check_count,tasks=total,proof_chunks=chunks,retained_tasks=len(actual),excluded_tasks=total-len(actual),retained_groups=groups,unsupported_retained=unsupported,ordered_retained_indices_sha256=digest,index_manifest_sha256=PINS[n][0],proof_manifest_sha256=PINS[n][1],selection_publication_sha256=sha(selected/'publication.json'),selection_groups_sha256=s['groups_sha256'],full_legacy_cohort_packet_equality=(n==33))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    result=dict(schema='d2-independent-indexed-selection-audit-v1',status='PASS',source_sha256=sha(Path(__file__)),lengths=[audit(n) for n in PINS])
    output=Path(__file__).with_name('selected32-33-audit.json');assert not output.exists()
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
