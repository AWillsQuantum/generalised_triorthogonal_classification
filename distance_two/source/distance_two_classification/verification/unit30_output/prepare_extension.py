"""Exactly the invariant old-cap fallback subset, with no omitted physical index."""
from pathlib import Path
import json,hashlib,shutil
H=Path(__file__).resolve().parent;D=H.parents[1]
import collect
sha=collect.sha;read=collect.read;encode=collect.encode
parent=H/'input13';manifest=read(parent/'manifest.json');audit=H/'full13-normalization-audit/audit.json';report=read(audit);assert report['passed'] and report['complete_normalization_coverage'] and report['input_manifest_sha256']==sha(parent/'manifest.json')
rows=[];registry=[];results=D/'results/perlmutter/unit30-normalization-796d1c76d33b39c8'
for tag,part in manifest['parts'].items():
 answers=[json.loads(s)for s in (results/tag/'answers.jsonl').open()];records=[json.loads(s)for s in(parent/part['file']).open()];assert len(records)==len(answers)
 selected=[r for r,v in zip(records,answers,strict=True)if not v['normalization']['bounded']]
 (registry if part['kind']=='registry'else rows).extend(selected)
assert len(rows)==142 and len(registry)==11
folder=H/'input13-cap2048';assert not folder.exists();folder.mkdir();parts={}
for i in range(8):
 selected=rows[len(rows)*i//8:len(rows)*(i+1)//8];tag=f'k13-part{i:02}';path=folder/(tag+'.jsonl');path.write_bytes(b''.join(encode(r)for r in selected));parts[tag]=dict(kind='physical',k=13,file=path.name,records=len(selected),sha256=sha(path))
p=folder/'registry.json';p.write_bytes(encode(registry));r=folder/'registry-part00.jsonl';r.write_bytes(b''.join(encode(v)for v in registry));parts['registry-part00']=dict(kind='registry',file=r.name,records=len(registry),sha256=sha(r))
out=dict(schema='d2-unit30-normalization-extension-corpus-v1',parent_manifest_sha256=sha(parent/'manifest.json'),parent_complete_audit_sha256=sha(audit),raw_sha256=manifest['raw_sha256'],prior_identity_sha256=manifest['prior_identity_sha256'],registry_sha256=sha(p),normalizer_source_sha256=sha(H/'cap2048/normalize.cpp'),preparer_sha256=sha(__file__),parts=parts,scope='Exactly every unsupported physical and prior-ID record from the invariant1024-cap. All old bounded keys stay unchanged under the threshold-only q13 extension.')
(folder/'manifest.json').write_bytes(encode(out))
sourcefiles={n:(H/'cap2048/normalize.cpp'if n=='normalize.cpp'else H/n)for n in('stream_batch.py','controller.py','process_control.py','algebra.py','normalize.cpp')}
bodies={n:p.read_bytes()for n,p in sourcefiles.items()};bodies['controller.py']=bodies['controller.py'].replace(b"'--chunk','64'",b"'--chunk','8'")
m={n:hashlib.sha256(b).hexdigest()for n,b in bodies.items()};body=encode(m);release='unit30-normalization-'+hashlib.sha256(body).hexdigest()[:16];source=D/'staging'/release;assert not source.exists();source.mkdir();[(source/n).write_bytes(b)for n,b in bodies.items()];(source/'manifest.json').write_bytes(body)
print(json.dumps(dict(manifest_sha256=sha(folder/'manifest.json'),source=release,physical=len(rows),registry=len(registry))))
