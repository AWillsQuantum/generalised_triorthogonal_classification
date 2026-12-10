import pathlib,json,subprocess,time
import collect
H=pathlib.Path(__file__).resolve().parent;r=collect.read(H/'fallback12-kernel-equivalence-partial.json');group=next(g for g in r['groups']if g['descriptor_sha256'].startswith('df9327'));records=[x['record']for x in group['members']];native=H/'kernel_graph12';out=[]
for row in records:
 begun=time.monotonic();p=subprocess.run([str(native.resolve())],input=' '.join(map(str,[12,*row['words']]))+'\n',text=True,capture_output=True,check=True,timeout=120);answer=json.loads(p.stdout);assert collect.physical_words([collect.combine(row['physical_rows'],x)for x in answer['basis']])==answer['words'];out.append(dict(record=row,answer=answer,seconds=time.monotonic()-begun));print(row['index'],out[-1]['seconds'],answer['words'],flush=True)
p=H/'kernel-graph12-pilot.json';assert not p.exists();p.write_bytes(collect.encode(dict(passed=True,records=out,evidence={x.name:collect.sha(x)for x in [H/'kernel_graph12.cpp',H/'kernel_colors.hpp',native,native.with_suffix('.build.json'),H/'probe_kernel_graph12.py']})))
