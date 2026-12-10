"""Real official-range replay and coherent provenance faults for incremental queries."""
import argparse,copy,json,shutil,struct
from pathlib import Path
import extract_ranges_fast as worker
from prepare import D2,HERE,read,sha,save

def independent_rank(rows):
    basis={}
    for x in rows:
        while x:
            bit=x&-x
            if bit not in basis:basis[bit]=x;break
            x^=basis[bit]
    return len(basis)
def physical(rows):
    assert independent_rank([*rows,(1<<30)-1])==12
    assert all((x&y).bit_count()%2==0 for x in [*rows,(1<<30)-1]for y in [*rows,(1<<30)-1])
    assert len({tuple((x>>j)&1 for x in rows)for j in range(30)})==30
    contractions=[]
    for x in rows:
        value=0;i=0
        for j,y in enumerate(rows):
            for z in rows[j:]:value|=((x&y&z).bit_count()&1)<<i;i+=1
        contractions.append(value)
    assert independent_rank(contractions)==11

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle',type=Path);p.add_argument('bundle_sha256');p.add_argument('output',type=Path);a=p.parse_args();assert sha(a.bundle)==a.bundle_sha256
    a.output.mkdir(parents=True,exist_ok=False);body=read(a.bundle);original=body['ranges'][0];queries=a.output/'queries.json'
    result=worker.extract(argparse.Namespace(bundle=a.bundle,bundle_sha256=a.bundle_sha256,output=queries));q=read(queries)
    with worker.local(body['physical']).open('rb')as raw:
        for x in q['queries']:
            raw.seek(44*x['source_bindings']['physical_index']);assert list(struct.unpack('>11I',raw.read(44)))==x['rows'];physical(x['rows'])
    failures=[]
    for kind in ('negative-range','wrong-range-digest','wrong-normalized-index','duplicate-range'):
        directory=a.output/kind;directory.mkdir();bundle=copy.deepcopy(body);bundle['ranges']=[copy.deepcopy(original)]
        if kind=='duplicate-range':bundle['ranges'].append(copy.deepcopy(original))
        else:
            entry=bundle['ranges'][0];receipt=read(worker.local(entry['receipt']));r=directory/'receipt.json';binary=r.with_suffix('.bin');shutil.copyfile(worker.local(entry['receipt']).with_suffix('.bin'),binary)
            if kind=='negative-range':receipt['inputs']['range_id']=-1
            if kind=='wrong-normalized-index':
                data=bytearray(binary.read_bytes());index=struct.unpack_from('>Q',data,64)[0];struct.pack_into('>Q',data,64,index+1);binary.write_bytes(data);receipt['data_sha256']=sha(binary)
            if kind=='wrong-range-digest':
                plan=read(worker.local(entry['plan']));idx=receipt['inputs']['range_id'];plan['ranges'][idx]['sha256']='0'*64;pp=directory/'plan.json';save(pp,plan)
                identity=read(worker.local(entry['identity']));identity['plan_sha256']=sha(pp);ip=directory/'identity.json';save(ip,identity)
                receipt['inputs']['identity_sha256']=sha(ip);receipt['inputs']['range']=plan['ranges'][idx]
                entry.update(plan=str(pp.resolve()),plan_sha256=sha(pp),identity=str(ip.resolve()),identity_sha256=sha(ip))
            save(r,receipt);entry.update(receipt=str(r.resolve()),receipt_sha256=sha(r))
        bp=directory/'bundle.json';save(bp,bundle);out=directory/'queries.json'
        try:worker.extract(argparse.Namespace(bundle=bp,bundle_sha256=sha(bp),output=out))
        except (AssertionError,ValueError):failures.append(kind)
        else:raise AssertionError('Accepted '+kind)
        assert not out.exists()
    audit=dict(schema='d2-q11-real-official-range-controls-v1',status='PASS',bundle_sha256=a.bundle_sha256,extractor_sha256=sha(HERE/'extract_ranges_fast.py'),tester_sha256=sha(Path(__file__)),
               query_sha256=sha(queries),official_ranges=len(body['ranges']),unsupported_occurrences=q['input_positive_records'],fresh_queries=len(q['queries']),
               independent_low_pivot_physical_replay=True,rejected=failures,scope='Positive extraction controls against actual completed official intervals. No full output coverage assertion.')
    save(a.output/'audit.json',audit);print(json.dumps(audit),flush=True)

if __name__=='__main__':main()
