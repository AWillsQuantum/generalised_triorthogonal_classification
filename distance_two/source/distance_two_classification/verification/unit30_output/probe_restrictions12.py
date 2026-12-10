"""Bounded feasibility check on unresolved positive-map buckets; no class publication."""
import pathlib,json,subprocess,hashlib,collections,random
import collect
H=pathlib.Path(__file__).resolve().parent;read=collect.read;sha=collect.sha;encode=collect.encode
r=read(H/'fallback12-kernel-equivalence-partial.json');groups=[g for g in r['groups']if any(not x['found']for x in g['members'])];rows=[dict(descriptor=g['descriptor_sha256'],record=m['record'])for g in groups for m in g['members']]
words=[x['record']['words']for x in rows];test=[]
for i,w in enumerate(words):
 b=[1<<j for j in range(12)];rng=random.Random(120600+i)
 for _ in range(48):a,c=rng.sample(range(12),2);b[a]^=b[c]
 test.append(collect.abstract_image(12,w,b))
native=H/'descriptor12_restrictions';p=subprocess.run([str(native.resolve())],input=''.join(' '.join(map(str,[12,*w]))+'\n'for w in words+test),text=True,capture_output=True,check=True,timeout=120);reports=list(map(json.loads,p.stdout.splitlines()));assert reports[:len(words)]==reports[len(words):]
answers=[]
for row,value in zip(rows,reports):answers.append(dict(**row,restriction=value))
out=H/'restriction12-pilot.json';assert not out.exists();out.write_bytes(encode(dict(passed=True,records=len(words),basis_replays=len(words),answers=answers,evidence={p.name:sha(p)for p in[H/'fallback12-kernel-equivalence-partial.json',H/'probe_restrictions12.py',native,H/'descriptor12_restrictions.cpp',H/'kernel_colors.hpp',native.with_suffix('.build.json')]})))
for g in groups:
 values=[x for x in answers if x['descriptor']==g['descriptor_sha256']];print(g['descriptor_sha256'],[(x['record'].get('index',x['record'].get('output_id')),hashlib.sha256(encode(x['restriction'])).hexdigest()[:12],x['restriction']['selected_points'])for x in values])
