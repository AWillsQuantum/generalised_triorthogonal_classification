"""Extract fresh positive graph queries from independently completed official ranges.

The caller pins the bundle and each plan/identity/range receipt. Each selected
physical interval is hashed against the pinned plan; it is unnecessary to reread
the entire corpus for every chunk. This is positive-only extraction, never a
coverage or absence certificate.
"""
import argparse,hashlib,json,struct,sys
from pathlib import Path
from selected_records import selected
from prepare import HERE,D2,OLD,OLD_PIN,codec,package,read,save,sha
sys.path.insert(0,str(HERE.parent))
from reuse_maps import published_maps
from resolve import WORDS,BASIS,image,rank

def local(name):
    p=Path(name);p=(D2/p).resolve()if not p.is_absolute()else p.resolve();assert p.is_relative_to(D2);return p
def pathpin(body,key):
    p=local(body[key]);assert sha(p)==body[key+'_sha256'];return p

def extract(a):
    assert sha(a.bundle)==a.bundle_sha256;bundle=read(a.bundle)
    assert bundle['schema']=='d2-q11-completed-ranges-positive-bundle-v1'
    proofpath=pathpin(bundle,'proof');auditpath=pathpin(bundle,'audit');proof=read(proofpath);audit=read(auditpath)
    assert proof['schema']=='d2-projective-distributed-fixed-complete-v1'and proof['complete_projective_unit_sector']is True and(proof['n'],proof['k'])==(30,11)
    assert audit['schema']=='d2-distributed-fixed-independent-v1'and audit['status']=='PASS'and audit['complete_projective_unit_sector']is True
    assert audit['proof_sha256']==bundle['proof_sha256']and audit['logical_records_sha256']==proof['logical_records']['sha256']
    physical=local(bundle['physical'])if 'physical'in bundle else proofpath.parent/proof['logical_records']['file'];assert physical.stat().st_size==44*proof['projective_orbits']
    prior=D2/'results/unit30-q11-cohort-a985d61b18e4e02b/fallback/resolution.json';priorpin=sha(prior);known={raw:(can,basis)for raw,can,basis,_ in published_maps(prior,priorpin)}
    assert sha(OLD/'manifest.json')==OLD_PIN;old=read(OLD/'manifest.json');assert sha(OLD/'queries.json')==old['queries.json'];pending={tuple(q['words'])for q in read(OLD/'queries.json')['queries']}
    prior_batches=[]
    for path in sorted((D2/'cluster').glob('q11-graph-farm-v2-*-regular.json')):
        r=read(path);assert r['schema']=='d2-q11-positive-graph-farm-submission-v2'and r['registered']is True
        stage=D2/'staging'/r['snapshot'];assert sha(stage/'manifest.json')==r['manifest_sha256'];m=read(stage/'manifest.json');assert sha(stage/'queries.json')==m['files']['queries.json']
        q=read(stage/'queries.json');assert q['purpose']=='fresh-positive-fallback-maps'and q['complete_physical_domain']is False
        pending.update(tuple(x['words'])for x in q['queries']);prior_batches.append(dict(registration_sha256=sha(path),manifest_sha256=r['manifest_sha256']))
    c=codec();new={};skipped_known=skipped_submitted=unsupported=0;seen=set();evidence=[];cache={};pinned={}
    def cached_pin(entry,key):
        path=local(entry[key]);pin=entry[key+'_sha256']
        if path in pinned:assert pinned[path]==pin
        else:assert sha(path)==pin;pinned[path]=pin
        return path
    with physical.open('rb')as raw:
        for entry in bundle['ranges']:
            planpath=cached_pin(entry,'plan');identitypath=cached_pin(entry,'identity');receiptpath=pathpin(entry,'receipt')
            for path in (planpath,identitypath):
                if path not in cache:cache[path]=read(path)
            plan=cache[planpath];identity=cache[identitypath];receipt=read(receiptpath)
            assert plan['schema']=='d2-unit-native-normalization-plan-v1'and plan['complete_physical_domain']is True and(plan['n'],plan['k'])==(30,11)
            assert plan['input_sha256']==proof['logical_records']['sha256']and plan['producer_proof_sha256']==bundle['proof_sha256']and plan['records']==proof['projective_orbits']
            assert identity['schema']=='d2-unit-native-normalization-execution-v1'and identity['plan_sha256']==entry['plan_sha256']and identity['input_sha256']==plan['input_sha256']
            assert receipt['schema']=='d2-unit-native-normalization-range-v1'and receipt['inputs']['identity_sha256']==entry['identity_sha256']
            index=receipt['inputs']['range_id'];assert type(index)is int and 0<=index<len(plan['ranges']);interval=plan['ranges'][index];assert receipt['inputs']['range']==interval
            first=interval['first'];count=interval['count'];assert type(first)is int and type(count)is int and 0<=first<first+count<=plan['records']
            key=(first,count);assert key not in seen;seen.add(key)
            binary=receiptpath.with_suffix('.bin');assert sha(binary)==receipt['data_sha256'];stats=receipt['independent_replay']
            assert stats['status']=='PASS'and(stats['n'],stats['k'],stats['first'],stats['count'])==(30,11,first,count)
            records=selected(binary,(30,11,first,count),stats,c);assert len(records)==stats['unsupported']
            raw.seek(44*first);body=raw.read(44*count);assert len(body)==44*count and hashlib.sha256(body).hexdigest()==interval['sha256']
            binding=dict(bundle_sha256=a.bundle_sha256,proof_sha256=bundle['proof_sha256'],independent_fixed_audit_sha256=bundle['audit_sha256'],plan_sha256=entry['plan_sha256'],
                         identity_sha256=entry['identity_sha256'],range_receipt_sha256=entry['receipt_sha256'],normalized_sha256=receipt['data_sha256'],range_id=index,range=interval,
                         source_input_sha256=plan['input_sha256'],complete_output_sector=False)
            for record in records:
                if record['status']!=2:continue
                unsupported+=1;ordinal=record['index'];rows=list(struct.unpack_from('>11I',body,44*(ordinal-first)));c.replay(30,11,rows,record);words=c.words(rows);packed=WORDS.pack(*words)
                if packed in known:
                    can,basis=known[packed];basis=BASIS.unpack(basis);assert rank(basis)==11 and image(11,words,basis)==list(WORDS.unpack(can));skipped_known+=1;continue
                if tuple(words)in pending:skipped_submitted+=1;continue
                new.setdefault(tuple(words),dict(rows=rows,words=words,source_bindings=dict(binding,physical_index=ordinal)))
            evidence.append(dict(**binding,unsupported=stats['unsupported']))
    queries=[dict(query_id=i,**new[key])for i,key in enumerate(sorted(new))]
    for path,pin in pinned.items():assert sha(path)==pin
    closure=[Path(__file__),HERE/'selected_records.py',HERE/'prepare.py',HERE.parent/'reuse_maps.py',HERE.parent/'resolve.py',D2/'verification/unit_mid/output/algebra.py',D2/'verification/unit_native_output/codec.py']
    output=dict(schema='d2-q11-sparse-graph-queries-v2',purpose='fresh-positive-fallback-maps',complete_physical_domain=False,producer_sha256=sha(Path(__file__)),producer_sources={str(p.relative_to(D2)):sha(p)for p in closure},queries=queries,
                official_physical_proof_sha256=bundle['proof_sha256'],input_positive_records=unsupported,skipped_known=skipped_known,skipped_submitted=skipped_submitted,
                prior_publication_sha256=priorpin,old179_manifest_sha256=OLD_PIN,earlier_batches=prior_batches,range_evidence=evidence,
                source_scope='Completed official normalization intervals only. The physical corpus is complete; these selected positive queries are not an output-sector census.')
    a.output.parent.mkdir(parents=True,exist_ok=True);save(a.output,output)
    return package(a.output)if queries else dict(queries=0,unsupported=unsupported,skipped_known=skipped_known,skipped_submitted=skipped_submitted)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle',type=Path);p.add_argument('bundle_sha256');p.add_argument('output',type=Path);a=p.parse_args();print(json.dumps(extract(a)),flush=True)
