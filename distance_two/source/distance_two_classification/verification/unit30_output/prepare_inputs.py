"""Pin complete audited n30/k13 physical inputs and existing intrinsic13 identities."""
from pathlib import Path
import hashlib,json,sys
H=Path(__file__).resolve().parent;D=H.parents[1]
import stream_batch as runner
sha=runner.sha;read=runner.read;encode=runner.encode
rawpath=D/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-raw.jsonl';auditpath=D/'verification/projective_stream/n30-q13-audit.json';priorpath=D/'results/unit-high28-v1/identity.json'
assert sha(rawpath)=='4374127815240b6cd7944d821ee382418048fa3e71cf0830854bcf386fa7a838'
assert sha(priorpath)=='d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7'
audit=read(auditpath);assert audit['status']=='PASS' and audit['levels'][-1]['raw_sha256']==sha(rawpath)
raw=[json.loads(s)for s in rawpath.open()];census=raw.pop();assert len(raw)==census['nonzero_representatives']==45502
prior=read(priorpath);registry=[dict(index=i,output_id=v['output_id'],q=13,words=v['output_words'])for i,v in enumerate(prior['classes'].values())]
folder=H/'input13';assert not folder.exists();folder.mkdir();parts={}
for part in range(8):
 first=len(raw)*part//8;stop=len(raw)*(part+1)//8;tag=f'k13-part{part:02}';file=folder/(tag+'.jsonl');file.write_bytes(b''.join(encode(dict(index=i,raw=raw[i]))for i in range(first,stop)))
 parts[tag]=dict(kind='physical',k=13,file=file.name,records=stop-first,sha256=sha(file),first_index=first,stop_index=stop)
regfile=folder/'registry.json';regfile.write_bytes(encode(registry));regpart=folder/'registry-part00.jsonl';regpart.write_bytes(b''.join(encode(v)for v in registry));parts['registry-part00']=dict(kind='registry',file=regpart.name,records=len(registry),sha256=sha(regpart))
manifest=dict(schema='d2-unit30-normalization-corpus-v1',n=30,k=13,raw_path=str(rawpath.relative_to(D)),raw_sha256=sha(rawpath),census=census,ancestry_audit_sha256=sha(auditpath),proof_sha256=audit['levels'][-1]['proof_sha256'],prior_identity_sha256=sha(priorpath),registry_sha256=sha(regfile),normalizer_source_sha256=sha(H/'normalize.cpp'),preparer_sha256=sha(__file__),parts=parts)
(folder/'manifest.json').write_bytes(encode(manifest));print(json.dumps(dict(folder=str(folder),manifest_sha256=sha(folder/'manifest.json'),records=len(raw),parts=len(parts))))
