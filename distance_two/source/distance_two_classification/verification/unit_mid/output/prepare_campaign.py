"""Freeze complete unit-mid inputs and every existing output identity to bridge."""
import hashlib
import json
from pathlib import Path
import os

HERE=Path(__file__).resolve().parent;D2=HERE.parents[2]
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
    staging=D2/'staging';temp=staging/f'unit-mid-input.building-{os.getpid()}';temp.mkdir()
    directory=D2/'results/engaging/projective-descent-6dd9531222dd5d1c-n28';auditpath=D2/'verification/projective_stream/n28-q10-audit.json';audit=read(auditpath)
    assert audit['status']=='PASS' and audit['anchor_k']==12
    domainpath=D2/'baseline/tasks27-28.json';domain=read(domainpath)
    parts={};levels={};counts={10:835370,11:96825,12:4366}
    for k,number in ((10,16),(11,8),(12,4)):
        rawpath=directory/f'q{k:02}-raw.jsonl';proofpath=directory/f'q{k:02}-ledger.proof.json';proof=read(proofpath)
        assert sha(rawpath)==proof['raw_sha256']
        if k<12:assert next(v for v in audit['levels'] if v['k']==k)['raw_sha256']==sha(rawpath)
        else:assert proof['ledger_sha256']==audit['anchor_ledger_sha256']
        task=next(t for t in domain['tasks'] if (t['n'],t['r'],t['k'])==(28,1,k));assert task['check_rows']==[(1<<28)-1]
        tags=[f'k{k:02}-part{i:02}' for i in range(number)];streams=[(temp/(tag+'.jsonl')).open('wb') for tag in tags];sizes=[0]*number;weighted=0
        try:
            with rawpath.open() as source:
                for index,line in enumerate(source):
                    row=json.loads(line)
                    if row['kind']=='projective_census':census=row;assert not source.read(1);break
                    assert row['kind']=='raw_candidate' and all(row[key]==task[key] for key in ('n','r','k','check_rows'))
                    part=index%number;streams[part].write(encode(dict(index=index,raw=row)));sizes[part]+=1;weighted+=row['orbit_size']
        finally:
            for stream in streams:stream.close()
        assert index==counts[k]==sum(sizes)==census['nonzero_representatives'] and weighted==census['weighted_nonzero']
        assert census==proof['census']
        for i,tag in enumerate(tags):parts[tag]=dict(kind='physical',k=k,part=i,parts=number,file=tag+'.jsonl',records=sizes[i],sha256=sha(temp/(tag+'.jsonl')))
        levels[str(k)]=dict(task=task,raw_path=str(rawpath.relative_to(D2)),raw_sha256=sha(rawpath),proof_path=str(proofpath.relative_to(D2)),proof_sha256=sha(proofpath),census=census,part_tags=tags)
    frontierpath=D2/'results/frontier-through28-projective-partial.json';frontier=read(frontierpath)
    assert not frontier['complete_for_pareto'] and len(frontier['protocols'])==10550
    scopepath=D2/frontier['output_identity']['manifest_path'] if not Path(frontier['output_identity']['manifest_path']).is_absolute() else Path(frontier['output_identity']['manifest_path'])
    if not scopepath.exists():scopepath=D2/'results/unit-high28-v1/identity.json'
    assert sha(scopepath)==frontier['output_identity']['manifest_sha256']
    intervalpath=D2/'results/interval29-layers-n29-8606f6bfae19abac.json';interval=read(intervalpath);assert interval['complete']
    extra=D2/'verification/alternating_mass/gf8-n30-witness.json';extra_audit=D2/'verification/alternating_mass/gf8-n30-audit.json'
    assert read(extra_audit)['status']=='PASS' and read(extra_audit)['witness_sha256']==sha(extra)
    known={};origins={};excluded_high=[]
    for origin,rows in [('through28',frontier['protocols']),('interval29',interval['protocols']),('explicit_gf8_n30',[read(extra)['protocol']])]:
        for row in rows:
            q=row['intrinsic_k'];name=row['output_id']
            if q>12:excluded_high.append(name);continue
            assert name==('Q' if q<=6 else 'GQ')+str(q)+'_'+''.join(f'{w:016x}' for w in row['output_words'])
            item=dict(output_id=name,q=q,words=row['output_words'])
            assert known.setdefault(name,item)==item;origins.setdefault(name,[]).append(origin)
    tags=[f'registry-part{i:02}' for i in range(4)];streams=[(temp/(tag+'.jsonl')).open('wb') for tag in tags];sizes=[0]*4
    try:
        for index,name in enumerate(sorted(known)):
            part=index%4;streams[part].write(encode(dict(index=index,**known[name])));sizes[part]+=1
    finally:
        for stream in streams:stream.close()
    for i,tag in enumerate(tags):parts[tag]=dict(kind='registry',part=i,parts=4,file=tag+'.jsonl',records=sizes[i],sha256=sha(temp/(tag+'.jsonl')))
    registry=dict(classes=known,origins=origins,part_tags=tags,excluded_intrinsic_above12=sorted(set(excluded_high)),
        scope='Existing identities above intrinsic12 cannot occur in these three physical tasks and remain unchanged under their original scoped manifest.')
    (temp/'registry.json').write_bytes(encode(registry))
    manifest=dict(schema='d2-unit-mid-input-manifest-v1',normalizer_source_sha256=sha(HERE/'normalize.cpp'),parts=parts,levels=levels,
        registry_sha256=sha(temp/'registry.json'),domain_sha256=sha(domainpath),trusted_streamed_ancestry_sha256=sha(auditpath),
        through28_frontier_sha256=sha(frontierpath),through28_output_identity_sha256=sha(scopepath),interval29_sha256=sha(intervalpath),
        extra_gf8_witness_sha256=sha(extra),extra_gf8_audit_sha256=sha(extra_audit),preparer_sha256=sha(Path(__file__)),
        scope='All unit28 physical k10,11,12 nonzero projective candidates, plus existing output identities; normalization may report an unresolved invariant branch and never fabricates a key.')
    (temp/'manifest.json').write_bytes(encode(manifest));final=staging/('unit-mid-input-'+sha(temp/'manifest.json')[:16]);assert not final.exists();temp.replace(final)
    print(json.dumps(dict(input=str(final),manifest_sha256=sha(final/'manifest.json'),parts=len(parts),physical_candidates=sum(counts.values()),registry_classes=len(known))),flush=True)
if __name__=='__main__':main()
