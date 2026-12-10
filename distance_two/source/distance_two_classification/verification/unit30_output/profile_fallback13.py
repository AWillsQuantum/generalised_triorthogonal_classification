"""Exact finite-sector descriptor partition; equality remains unresolved."""
import collections,json,pathlib,random,subprocess
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
fallbacks=read(H/'cap2048-normalization-audit/fallbacks.json');raw=list(map(json.loads,(D/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-raw.jsonl').open()));raw.pop();prior=read(H/'prior13-global-aliases.json');native=D/'verification/intrinsic_normalization/descriptor';build=read(native.with_suffix('.build.json'));assert sha(native)==build['hashes']['descriptor']
records=[]
for v in fallbacks:
 if v['kind']=='physical':records.append(dict(kind='physical',index=v['index'],words=collect.physical_words(raw[v['index']]['logical_rows'])))
 else:records.append(dict(kind='prior',output_id=v['output_id'],words=prior['classes'][v['output_id']]['primary_words']))
assert len(records)==48
rows=[]
for i,record in enumerate(records):
 basis=[1<<j for j in range(13)];rng=random.Random(19000+i)
 for _ in range(52):a,b=rng.sample(range(13),2);basis[a]^=basis[b]
 rows.extend([record['words'],collect.abstract_image(13,record['words'],basis)])
proc=subprocess.run([str(native.resolve())],input=''.join(' '.join(map(str,[13,*w]))+'\n'for w in rows),text=True,capture_output=True,check=True,timeout=120)
reports=list(map(json.loads,proc.stdout.splitlines()));assert len(reports)==96;groups=collections.defaultdict(list);descriptors={}
for i,r in enumerate(records):
 a,b=reports[2*i:2*i+2];assert a==b and not a['bounded'] and a['primal_points']>2048
 exact=encode([13,a['descriptor']]);key=__import__('hashlib').sha256(exact).hexdigest();assert key not in descriptors or descriptors[key]==a['descriptor'];descriptors[key]=a['descriptor'];groups[key].append(r)
out=H/'fallback13-descriptor-profile.json';assert not out.exists();out.write_bytes(encode(dict(passed=True,scope='Complete cap2048-unbounded intrinsic13 physical unit30/k13 sector plus all cap2048-unbounded prior through29 intrinsic13 IDs. Distinct full descriptor arrays separate classes; equal descriptors require explicit invertible-basis equivalence proof. No new IDs are admitted here.',records=48,random_basis_replays=48,groups=dict(groups),descriptors=descriptors,evidence={str(p.relative_to(D)):sha(p)for p in[H/'profile_fallback13.py',H/'cap2048-normalization-audit/audit.json',H/'cap2048-normalization-audit/fallbacks.json',H/'prior13-global-aliases.json',native,native.with_suffix('.build.json'),D/'verification/intrinsic_normalization/descriptor.cpp',D/'verification/intrinsic_normalization/normalize.cpp',H/'collect.py']})))
print(json.dumps(dict(groups=len(groups),bucket_sizes=dict(collections.Counter(map(len,groups.values()))),sha256=sha(out))))
