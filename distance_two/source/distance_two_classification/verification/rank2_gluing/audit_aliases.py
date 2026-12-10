"""Replay the original rank-two-relevant output dictionary without producer imports."""
import argparse, collections, gzip, hashlib, itertools, json
from pathlib import Path

D=Path(__file__).resolve().parents[2]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def rank(rows):
    piv={}
    for x in rows:
        while x:
            b=x&-x
            if b in piv:x^=piv[b]
            else:piv[b]=x;break
    return len(piv)
def subsets(q):
    return sorted((s for d in (1,2,3)for s in itertools.combinations(range(q),d)),key=lambda s:(max(s),len(s),s))
def shape(q,words):
    ss=subsets(q);bits=[words[i//64]>>(i%64)&1 for i in range(len(ss))]
    assert len(words)==(len(ss)+63)//64 and words[-1]>>(len(ss)%64 or 64)==0
    return dict(zip(ss,bits,strict=True))
def relevant(q,words):
    v=shape(q,words)
    return not any(x for s,x in v.items()if len(s)==1)and any(x for s,x in v.items()if len(s)==2)
def image(q,words,basis):
    assert len(basis)==rank(basis)==q and all(0<x<1<<q for x in basis)
    values=shape(q,words)
    contractions=[[sum(values[tuple(sorted({i,j,k}))]<<k for k in range(q))for j in range(q)]for i in range(q)]
    def evaluate(x,y,z):
        w=0
        while x:
            bit=x&-x;i=bit.bit_length()-1;x^=bit;t=y
            while t:
                bit=t&-t;j=bit.bit_length()-1;t^=bit;w^=contractions[i][j]
        return(w&z).bit_count()&1
    bits=[]
    for s in subsets(q):
        if len(s)==1:i=s[0];bits.append(evaluate(basis[i],basis[i],basis[i]))
        elif len(s)==2:i,j=s;bits.append(evaluate(basis[i],basis[i],basis[j]))
        else:i,j,k=s;bits.append(evaluate(basis[i],basis[j],basis[k]))
    return[sum(v<<j for j,v in enumerate(bits[i:i+64]))for i in range(0,len(bits),64)]
def main():
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);p.add_argument('--pin',required=True);p.add_argument('output',type=Path);a=p.parse_args();assert __debug__ and not a.output.exists()
    assert sha(a.folder/'aliases.json')==a.pin;v=read(a.folder/'aliases.json');assert v['status']=='PASS'and sha(a.folder/'targets.json')==v['targets_sha256'];t=read(a.folder/'targets.json');assert t['status']=='PASS'
    for name,pin in v['source_sha256'].items():assert sha(D/name)==pin
    worker=D/'verification/intrinsic_normalization/normalize';assert sha(worker)==v['identity']['binary_sha256']and sha(worker.with_suffix('.build.json'))==v['identity']['build_sha256']
    evidence_classes={};relevant_candidates=excluded_candidates=0
    def observe(row):
        nonlocal relevant_candidates,excluded_candidates
        q=row['intrinsic_k'];words=row['output_words']
        if not relevant(q,words):excluded_candidates+=1;return
        relevant_candidates+=1;oid=row['output_id'];entry=(q,words)
        if oid in evidence_classes:assert evidence_classes[oid]==entry
        evidence_classes[oid]=entry
    for rel,pin in t['evidence'].items():
        path=D/rel;assert sha(path)==pin;obj=read(path)
        rows=obj.get('candidates',obj.get('protocols',[]))
        if isinstance(rows,list):
            for row in rows:observe(row)
        if 'result'in obj and 'target'in obj and 'output_id'in obj:
            observe(dict(obj['target']['raw'],output_id=obj['output_id'],output_words=obj['result']['output_words']))
    assert evidence_classes.keys()==t['classes'].keys()==v['records'].keys()
    assert relevant_candidates==t['counts']['relevant_candidates']and excluded_candidates==t['counts']['invariant_disjoint_candidates']
    normalized={};unsupported=[]
    for oid,r in v['records'].items():
        original=t['classes'][oid];assert evidence_classes[oid]==(r['q'],r['words'])
        assert all(r[k]==original[k]for k in original)
        q=r['q'];cache=a.folder/'cache'/r['cache'];assert sha(cache)==r['cache_sha256'];c=read(cache)
        assert c['inputs']==dict(q=q,words=r['words'],identity=v['identity'])and c['result']['bounded']==r['bounded']
        if r['bounded']:
            assert c['result']['basis']==r['primary_to_normal_basis']and c['result']['words']==r['normalized_words']
            assert image(q,r['words'],r['primary_to_normal_basis'])==r['normalized_words']
            tag=str(q)+'_'+''.join(f'{x:016x}'for x in r['normalized_words']);normalized.setdefault(tag,[]).append(oid)
        else:assert 'words'not in c['result'];unsupported.append(oid)
    assert normalized==v['normalized_classes']and unsupported==v['unsupported_original_ids']
    namedpath=D/'results/verified-named-nonalternating-28-29-31-33.json.gz';assert sha(namedpath)=='a92c141bb119f3cf08178b0de006a241d82d4052be9343f05e4b6eaf3522533e';named=json.loads(gzip.decompress(namedpath.read_bytes()));overlap=0;diagonal_disjoint=0
    for tag,entry in named['bounded'].items():
        q=int(tag.split('_')[0]);text=entry['output_id'].split('_')[1];words=[int(text[i:i+16],16)for i in range(0,len(text),16)]
        if not relevant(q,words):diagonal_disjoint+=1;assert tag not in normalized;continue
        normal=[int(tag.split('_')[1][i:i+16],16)for i in range(0,len(tag.split('_')[1]),16)];assert image(q,words,entry['basis'])==normal
        if tag in normalized:assert normalized[tag]==[entry['output_id']];overlap+=1
    report=dict(schema='d2-rank2-original-alias-independent-audit-v1',status='PASS',aliases_sha256=a.pin,targets_sha256=v['targets_sha256'],source_sha256=sha(Path(__file__).resolve()),original_ids=len(v['records']),bounded_classes=len(normalized),unsupported_original_ids=unsupported,observed_relevant_candidates=relevant_candidates,observed_invariant_disjoint_candidates=excluded_candidates,named_prior_overlaps=overlap,named_prior_invariant_disjoint_classes=diagonal_disjoint,named_prior_sha256=sha(namedpath),scope='Every original receipt candidate is independently classified by its invariant diagonal/bilinear sector; all relevant original IDs, costs and every bounded basis are retained/replayed. Nonzero-diagonal outputs are GL-invariantly disjoint. Unsupported outputs retain original identities.')
    a.output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
