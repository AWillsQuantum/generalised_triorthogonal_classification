"""Extract only fresh positive tensors from a pinned independently checked prefix."""
import argparse,json,sqlite3,struct,sys
from pathlib import Path
from prepare import HERE,D2,OLD,OLD_PIN,codec,package,read,save,sha
sys.path.insert(0,str(HERE.parent))
from reuse_maps import published_maps
from resolve import image,rank,WORDS,BASIS

def extract(a):
    assert sha(a.audit)==a.audit_sha256;proof=read(a.audit);root=a.audit.parent;parent=root.parent
    assert proof['schema']=='d2-unit11-positive-prefix-profile-v1'and proof['status']=='PASS'
    assert proof['complete_sector']is False and proof['complete_requested_probe']is False
    metadata=parent/'input.json';assert sha(metadata)==proof['input_manifest_sha256'];source=read(metadata)
    assert source['schema']=='d2-unit11-partial-full-corpus-profile-v1'and source['classification_complete']is False
    physical=parent/'logical-u32be.bin';assert sha(physical)==source['input_sha256']and physical.stat().st_size==44*source['records']
    binary=root/'completed-record-prefix.bin';assert sha(binary)==proof['reframed_complete_prefix_sha256']
    stream=root/'unsupported-prefix.jsonl';assert sha(stream)==proof['unsupported_sha256']
    stats=proof['independent_replay'];assert stats['status']=='PASS'and(stats['n'],stats['k'],stats['count'],stats['unsupported'])==(30,11,proof['records'],proof['unsupported'])
    c=codec();records=list(c.read(binary,(30,11,stats['first'],stats['count'])));selected={r['index']:r for r in records if r['status']==2};assert len(selected)==proof['unsupported']
    packets=[json.loads(line)for line in stream.open()];assert len(packets)==len(selected)and [r['fixture_index']for r in packets]==sorted(selected)
    prior=D2/'results/unit30-q11-cohort-a985d61b18e4e02b/fallback/resolution.json';prior_pin=sha(prior);known={raw:(can,basis)for raw,can,basis,_ in published_maps(prior,prior_pin)}
    assert sha(OLD/'manifest.json')==OLD_PIN;old=read(OLD/'manifest.json');assert sha(OLD/'queries.json')==old['queries.json']
    queued={tuple(r['words'])for r in read(OLD/'queries.json')['queries']}
    new={};skipped=[]
    with physical.open('rb')as f:
        for row in packets:
            idx=row['fixture_index'];matches=[s for s in source['segments']if s['fixture_first']<=idx<s['fixture_first']+s['count']];assert len(matches)==1;s=matches[0]
            assert row['physical_index']==s['source_first']+idx-s['fixture_first']
            assert row['source_canonical_sha256']==source['source_canonical_sha256']and row['source_input_sha256']==source['input_sha256']and row['normalized_sha256']==sha(binary)
            assert(row['n'],row['k'],row['check_rows'])==(30,11,[(1<<30)-1]);f.seek(44*idx);rows=list(struct.unpack('>11I',f.read(44)));assert rows==row['logical_rows']
            c.replay(30,11,rows,selected[idx]);words=c.words(rows);assert words==row['tensor_words'];key=WORDS.pack(*words)
            if key in known:
                can,basis=known[key];basis=BASIS.unpack(basis);assert rank(basis)==11 and image(11,words,basis)==list(WORDS.unpack(can));skipped.append(dict(physical_index=row['physical_index'],reason='already_published_exact_tensor_map'));continue
            if tuple(words)in queued:skipped.append(dict(physical_index=row['physical_index'],reason='already_in_separate_179_query_batch'));continue
            binding=dict(input_manifest_sha256=sha(metadata),independent_prefix_audit_sha256=a.audit_sha256,normalized_prefix_sha256=sha(binary),unsupported_stream_sha256=sha(stream),
                         source_canonical_sha256=source['source_canonical_sha256'],source_input_sha256=source['input_sha256'],fixture_index=idx,physical_index=row['physical_index'],complete_sector=False)
            new.setdefault(tuple(words),dict(rows=rows,words=words,source_bindings=binding))
    queries=[dict(query_id=i,**new[key])for i,key in enumerate(sorted(new))]
    result=dict(schema='d2-q11-sparse-graph-queries-v2',purpose='fresh-positive-fallback-maps',complete_physical_domain=False,producer_sha256=sha(Path(__file__)),queries=queries,
                prior_publication_sha256=prior_pin,old179_manifest_sha256=OLD_PIN,skipped=skipped,input_positive_records=len(packets),
                source_scope='Completed independently replayed records from a finite partial probe only; no completeness or negative classification claim.')
    a.output.parent.mkdir(parents=True,exist_ok=True);save(a.output,result)
    return package(a.output)if queries else dict(queries=0,scope='No fresh exact tensor words in this positive packet')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('audit',type=Path);p.add_argument('audit_sha256');p.add_argument('output',type=Path);a=p.parse_args();print(json.dumps(extract(a)),flush=True)
