"""Independent streamed rank-two frontier, physical, width, and coverage audit."""
import argparse, collections, gzip, hashlib, itertools, json, sqlite3, struct, sys
from pathlib import Path
from audit_aliases import rank, image, shape, subsets

D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'))
from json_stream import Parser
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def add(rows,mask):
    out=0
    for i,row in enumerate(rows):
        if mask>>i&1:out^=row
    return out
def physical_words(rows):
    values=[]
    for indices in subsets(len(rows)):
        x=(1<<30)-1
        for j in indices:x&=rows[j]
        values.append(x.bit_count()%2)
    return[sum(v<<j for j,v in enumerate(values[i:i+64]))for i in range(0,len(values),64)]
def optimal(raw):
    H=raw['check_rows'];R=raw['logical_rows']+H;N=len(R)
    labels=[sum((h>>j&1)<<i for i,h in enumerate(H))for j in range(30)]
    assert set(labels)=={1,2,3}
    for label in (1,2,3):
        outside=sum(1<<j for j,s in enumerate(labels)if s!=label)
        if rank([r&outside for r in R])<N:return N-1
    return N
def check_physical(row):
    H=row['check_rows'];L=row['logical_rows'];k=row['k'];R=L+H
    assert row['n']==30 and row['r']==len(H)==2 and 4<=k<=12
    assert row['N']==len(R)==rank(R)==k+2 and len(L)==k
    assert all(type(x)is int and 0<=x<1<<30 for x in R)
    assert len({tuple(x>>j&1 for x in R)for j in range(30)})==30
    assert all((h&a&b).bit_count()%2==0 for h in H for a in R for b in R)
    assert all(x.bit_count()%2==0 for x in L)
    assert any((a&b).bit_count()%2 for a in L for b in L)
    pair_rows=[a&b for a,b in itertools.combinations_with_replacement(L,2)]
    q=rank([sum(((r&x).bit_count()%2)<<i for i,x in enumerate(pair_rows))for r in L])
    assert q==row['intrinsic_k']
    basis=row['basis_in_logical_rows'];assert len(basis)==rank(basis)==q and all(0<x<1<<k for x in basis)
    assert physical_words([add(L,x)for x in basis])==row['output_words']
    labels=[sum((h>>j&1)<<i for i,h in enumerate(H))for j in range(30)]
    assert row['d_Z']==2 and row['error_coefficient']==sum(labels.count(x)*(labels.count(x)-1)//2 for x in (1,2,3))
    assert row['w']==optimal(row)
    schedule=row['schedule'];order=schedule['order_1based'];assert sorted(order)==list(range(1,31))
    prefix=0;suffix=(1<<30)-1;profile=[]
    for j in order:
        b=1<<(j-1);prefix|=b
        profile.append(rank([r&prefix for r in R])+rank([h&suffix for h in H])-2);suffix^=b
    assert max(profile)==row['w']==schedule['width']and profile==schedule['live_rows']
    execution=[int(s[::-1],2)for s in schedule['rows_in_execution_order']]
    permuted=[sum((r>>(j-1)&1)<<i for i,j in enumerate(order))for r in R]
    assert rank(execution)==len(R)==rank(execution+permuted)
    assert rank(execution[k:])==2==rank(execution[k:]+permuted[k:])
    intervals=[((r&-r).bit_length(),30 if i<k else r.bit_length())for i,r in enumerate(execution)]
    assert[sum(a<=j<=b for a,b in intervals)for j in range(1,31)]==profile

def main():
    p=argparse.ArgumentParser();p.add_argument('frontier',type=Path);p.add_argument('--pin',required=True);p.add_argument('--input',type=Path,action='append',required=True);p.add_argument('output',type=Path);a=p.parse_args();assert __debug__ and not a.output.exists()
    assert sha(a.frontier/'publication.json')==a.pin;pub=read(a.frontier/'publication.json');assert pub['status']=='PASS'and sha(a.frontier/'frontier.json.gz')==pub['frontier_sha256']
    for rel,pin in pub['source_sha256'].items():assert sha(D.parent/rel)==pin
    manifests={};level_sources={};databases=[];covered=collections.defaultdict(set);minimum={};parts_missing=0;fallbacks=0
    for folder in a.input:
        m=read(folder/'manifest.json');pin=sha(folder/'manifest.json');assert pin not in manifests;manifests[pin]=(folder,m)
    for rel,evidence in pub['cohort_evidence'].items():
        folder=D/rel;assert sha(folder/'audit.json')==evidence['audit_sha256'];audit=read(folder/'audit.json');assert audit['status']=='PASS'and sha(folder/'classes.sqlite')==evidence['database_sha256']==audit['database_sha256'];inp,m=manifests[evidence['input_manifest_sha256']];parts_missing+=len(audit['missing_parts']);fallbacks+=audit['unresolved_fallback_records']
        db=sqlite3.connect('file:'+str(folder/'classes.sqlite')+'?mode=ro',uri=True);databases.append(db)
        for key,k in db.execute('SELECT key,min(k) FROM physical WHERE bounded=1 GROUP BY key'):minimum[key]=min(k,minimum.get(key,k))
        for lev,info in m['levels'].items():assert lev not in level_sources;level_sources[lev]=(db,inp,m,info);covered[info['check_space_id']].add(info['k'])
    domain=D/'data/rank2-maximal-seeds30.json';assert sha(domain)=='32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a';expected={g['check_space_id']for g in read(domain)['groups']};missing={h:sorted(set(range(4,13))-covered[h])for h in sorted(expected)if set(range(4,13))-covered[h]}
    assert missing==pub['missing_logical_levels']and parts_missing==pub['missing_normalization_parts']
    filehashes={};streams={}
    def original(lev,idx):
        db,folder,m,_=level_sources[lev];part,offset=db.execute('SELECT part,input_offset FROM physical WHERE level=? AND idx=?',(lev,idx)).fetchone();path=folder/m['parts'][part]['file']
        if path not in filehashes:assert sha(path)==m['parts'][part]['sha256'];filehashes[path]=sha(path)
        if path not in streams:
            if len(streams)>=32:streams.pop(next(iter(streams))).close()
            streams[path]=path.open('rb')
        f=streams[path];f.seek(offset);v=json.loads(f.readline());assert v['index']==idx;return v['raw']
    aliasespath=D/'results/rank2-original-n30-aliases/aliases.json';assert sha(aliasespath)==pub['registry_pins']['n30_aliases_sha256'];aliases=read(aliasespath)
    namedpath=D/'results/verified-named-nonalternating-28-29-31-33.json.gz';assert sha(namedpath)==pub['registry_pins']['named_dictionary_sha256'];named=json.loads(gzip.decompress(namedpath.read_bytes()));known={}
    def keybytes(tag):
        q,text=tag.split('_');return bytes([int(q)])+bytes.fromhex(text)
    for tag,v in named['bounded'].items():known[keybytes(tag)]=(v['output_id'],list(v['costs']))
    for tag,ids in aliases['normalized_classes'].items():
        assert len(ids)==1;r=aliases['records'][ids[0]];key=keybytes(tag)
        if key in known:assert known[key][0]==r['output_id'];known[key][1].extend(r['costs'])
        else:known[key]=(r['output_id'],list(r['costs']))
    fallback_records=collections.defaultdict(dict)
    for rel,pin in pub['fallback_evidence'].items():
        path=D/rel;assert sha(path)==pin;v=read(path)
        for r in v['records']:
            lev,idx=r['level'],r['index']
            if lev in level_sources and level_sources[lev][0].execute('SELECT 1 FROM physical WHERE level=? AND idx=? AND bounded=0',(lev,idx)).fetchone():fallback_records[r['output_id']][lev,idx]=r
    seen=set();bounded_seen=set();fallback_seen=set();count=0;metadata={};worst_case_width_classes=0;cohort_indices={}
    with gzip.open(a.frontier/'frontier.json.gz','rt')as f:
        parser=Parser(f);parser.expect('{');assert parser.value()=='protocols';parser.expect(':')
        for row in parser.array():
            oid=row['output_id'];assert oid not in seen;seen.add(oid);lev=row['source_level'];idx=row['source_index'];raw=original(lev,idx);assert all(row[k]==v for k,v in raw.items()if k!='kind');check_physical(row)
            source_db=level_sources[lev][0];db_index=databases.index(source_db);assert cohort_indices.setdefault(row['source_cohort'],db_index)==db_index
            if 'normalized_key'in row:
                key=bytes.fromhex(row['normalized_key']);assert key not in bounded_seen;bounded_seen.add(key);assert minimum[key]==row['k'];q=key[0];words=list(struct.unpack('>'+str((len(key)-1)//8)+'Q',key[1:]));entry=source_db.execute('SELECT key,quotient,basis FROM physical WHERE level=? AND idx=?',(lev,idx)).fetchone();assert entry[0]==key
                qb=json.loads(entry[1]);nb=json.loads(entry[2]);assert physical_words([add(raw['logical_rows'],add(qb,x))for x in nb])==words
                expected_oid=known[key][0]if key in known else f'NQ{q}_'+''.join(f'{w:016x}'for w in words);assert oid==expected_oid
                dominated=key in known and any(n<=30 and N<=row['N'] and w<=row['w'] and(n<30 or N<row['N'] or w<row['w'])for n,N,w in known[key][1]);assert row['dominated_by_verified_existing_cost']==dominated
                if row['w']==row['k']+2:
                    worst_case_width_classes+=1
                    for db in databases:
                        for other_lev,other_idx in db.execute('SELECT level,idx FROM physical WHERE key=? AND k=?',(key,row['k'])):assert optimal(original(other_lev,other_idx))==row['w']
            else:
                assert oid=='GQ11_'+''.join(f'{w:016x}'for w in row['output_words']);refs=fallback_records[oid];assert(lev,idx)in refs and refs[lev,idx]['output_words']==row['output_words'];assert row['k']==min(original(l,i)['k']for l,i in refs)
                if row['w']>row['k']+1:assert all(optimal(original(l,i))>=row['w']for l,i in refs if original(l,i)['k']==row['k'])
                fallback_seen.add(oid)
            count+=1
        while parser.peek()!='}':
            parser.expect(',');name=parser.value();parser.expect(':');assert name not in metadata;metadata[name]=parser.value()
        parser.expect('}');parser.end()
    assert count==pub['output_classes']and bounded_seen==minimum.keys()and fallback_seen==fallback_records.keys()
    assert all(pub[k]==v for k,v in metadata.items())
    assert bool(not missing and not parts_missing and not pub['unresolved_fallback_records'])==pub['complete_all_nonalternating_rank2']
    for path,pin in filehashes.items():assert sha(path)==pin
    for f in streams.values():f.close()
    report=dict(schema='d2-rank2-frontier-independent-audit-v1',status='PASS',publication_sha256=a.pin,frontier_sha256=pub['frontier_sha256'],physical_witnesses=count,bounded_classes=len(bounded_seen),original_fallback_classes=len(fallback_seen),all_minimum_k_witnesses_checked_for_upper_width_classes=worst_case_width_classes,complete_all_nonalternating_rank2=pub['complete_all_nonalternating_rank2'],missing_logical_levels=missing,missing_parts=parts_missing,unresolved_records=pub['unresolved_fallback_records'],source_sha256={str(p.relative_to(D)):sha(p)for p in(Path(__file__),D/'verification/rank2_gluing/audit_aliases.py',D/'baseline/indexed_domain/json_stream.py')},scope='Independent physical tensor and literal schedule replay, exact minimum physical k, and all remaining same-k witnesses when width is above its universal lower bound. Cohort incompleteness stays explicit; original/fallback identity admissions remain separately pinned.')
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
