"""Exactly the physical q13 branch remaining unsupported at cap2048."""
from pathlib import Path
import json
import collect
H=Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
manifest=read(H/'input13/manifest.json');audit=read(H/'full13-normalization-audit/audit.json');assert audit['passed'] and audit['complete_normalization_coverage']
rawpath=D/manifest['raw_path'];assert sha(rawpath)==manifest['raw_sha256'];raw=[json.loads(s)for s in rawpath.open()];raw.pop();records=[]
for tag in sorted(manifest['parts']):
 if not tag.startswith('k13-'):continue
 path=D/'results/perlmutter/unit30-normalization-796d1c76d33b39c8'/tag/'answers.jsonl';assert sha(path)==audit['parts_evidence'][tag]['answer_sha256']
 for line in path.open():
  v=json.loads(line);normal=v['normalization']
  if not normal['bounded'] and normal['primal_points']>2048:
   i=v['index'];assert raw[i]['intrinsic_k']==13;records.append(dict(index=i,raw=raw[i],normalizer_descriptor=normal))
assert len(records)==44
out=dict(schema='d2-unit30-exact-legacy-fallback-targets-v1',n=30,k=13,raw_sha256=sha(rawpath),normalization_audit_sha256=sha(H/'full13-normalization-audit/audit.json'),cap2048_source_sha256=sha(H/'cap2048/normalize.cpp'),preparer_sha256=sha(__file__),records=records)
p=H/'fallback13-targets.json';assert not p.exists();p.write_bytes(encode(out));print(sha(p))
