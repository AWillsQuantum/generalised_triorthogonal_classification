"""Record the isolated disk-backed q12 collector derivative; original collector unchanged."""
from pathlib import Path
H=Path(__file__).resolve().parent
s=(H/'collect.py').read_text()
def change(a,b):
 global s
 assert s.count(a)==1,(a[:80],s.count(a));s=s.replace(a,b)
change('import argparse,collections,hashlib,itertools,json,pathlib,sqlite3,struct','import argparse,collections,hashlib,itertools,json,pathlib,sqlite3,struct,subprocess')
change(" p.add_argument('--results'", " p.add_argument('--replay-native',type=pathlib.Path,required=True);p.add_argument('--registry-reuse',type=pathlib.Path,required=True);p.add_argument('--registry-reuse-sha256',required=True)\n p.add_argument('--results'")
change(" binaries={}\n", " build_native=read(a.replay_native.with_suffix('.build.json'));assert sha(a.replay_native)==build_native['binary_sha256'] and sha(H/'replay12.cpp')==build_native['source_sha256']\n assert sha(a.registry_reuse)==a.registry_reuse_sha256;reuse=read(a.registry_reuse)\n assert reuse['passed'] and reuse['schema']=='d2-explicit-translated-normalization-registry-v1' and reuse['q']==12 and reuse['normalizer_source_sha256']==sources['normalize.cpp']\n for f,h in (reuse['evidence']|reuse['physical_parts']).items():assert sha(H.parents[1]/f)==h\n registry=read(a.input/'registry.json');assert len(registry)==2945 and {x['output_id']:x for x in registry}=={k:v['record']for k,v in reuse['records'].items()}\n binaries={}\n")
change(" for tag,part in sorted(manifest['parts'].items()):\n", " for tag,part in sorted(manifest['parts'].items()):\n  if part['kind']=='registry':continue\n  assert part['kind']=='physical' and part['k']==12\n")
change("  total=bounded=0;unbounded=[];previous=-1;intrinsic=collections.Counter()", "  total=bounded=0;unbounded=[];previous=-1;intrinsic=collections.Counter();native_lines=[]")
start=s.index("    if part['kind']=='physical':\n     raw=record['raw']")
end=s.index("    if normal['bounded']:",start)
s=s[:start]+'''    raw=record['raw'];k=raw['k'];rows=raw['logical_rows'];unit=(1<<30)-1
    assert raw['n']==30 and raw['r']==1 and raw['check_rows']==[unit] and len(rows)==k==part['k']==12
    assert q==raw['intrinsic_k']==12 and raw['d_Z']==2 and raw['error_coefficient']==435
    assert len(qb)==q and all(type(v)is int for v in rows+qb) and type(normal['bounded'])is bool
    values=[idx,int(normal['bounded'])]+rows+qb
''' +s[end:]
start=s.index("     basis=normal['basis'];assert len(basis)==q")
end=s.index("    else:\n     assert q>=11",start)
s=s[:start]+'''     basis=normal['basis'];replay=normal['words'];assert len(basis)==12 and len(replay)==5 and all(type(x)is int for x in basis+replay)
     values+=basis+replay;outputkey=key(q,replay);bounded+=1
''' +s[end:]
change("    if part['kind']=='physical':db.execute", "    native_lines.append(' '.join(map(str,values))+'\\n')\n    if part['kind']=='physical':db.execute")
change("  db.commit();counts[tag]", "  payload=''.join(native_lines).encode();checked=subprocess.run([str(a.replay_native.resolve())],input=payload,capture_output=True,timeout=120,check=True);assert checked.stdout==f'{total} {bounded}\\n'.encode()\n  db.commit();counts[tag]")
change("  evidence[tag]=dict(receipt_sha256", "  evidence[tag]=dict(replay_input_sha256=hashlib.sha256(payload).hexdigest(),replay_output_sha256=hashlib.sha256(checked.stdout).hexdigest(),receipt_sha256")
change(" assert a.allow_partial or not missing", ''' for output_id,item in reuse['records'].items():
  record=item['record'];q=record['q'];basis=None;outputkey=None
  if item['bounded']:
   basis=item['primary_to_normal_basis'];assert len(basis)==q and rank(basis)==q and all(0<v<1<<q for v in basis)
   assert abstract_image(q,record['words'],basis)==item['normalized_words'];outputkey=key(q,item['normalized_words'])
  else:fallback.append(dict(part='translated-registry',index=record['index'],q=q,kind='registry',physical_k=None,output_id=output_id,descriptor=item['prior_normalization']))
  db.execute('INSERT INTO registry VALUES (?,?,?,?,?,?)',(output_id,q,int(item['bounded']),outputkey,json.dumps(record['words']),json.dumps(basis)))
 db.commit()
 assert a.allow_partial or not missing''')
change("schema='d2-unit30-independent-normalization-audit-v1'", "schema='d2-unit30-q12-streamed-independent-normalization-audit-v1'")
change("parts_evidence=evidence,scope=", "parts_evidence=evidence,replay_native_sha256=sha(a.replay_native),replay_build_sha256=sha(a.replay_native.with_suffix('.build.json')),replay_source_sha256=sha(H/'replay12.cpp'),registry_reuse_sha256=a.registry_reuse_sha256,scope=")
change("Every physical and abstract canonical basis is independently replayed.", "Every physical rank/projectivity and explicit canonical basis is independently replayed by the separate C++ low-pivot/parity checker. Every translated primary registry basis is independently replayed against the abstract tensor. The registry is explicitly translated prior evidence, never represented as a fresh native result.")
(H/'collect12.py').write_text(s)
print(H/'collect12.py')
