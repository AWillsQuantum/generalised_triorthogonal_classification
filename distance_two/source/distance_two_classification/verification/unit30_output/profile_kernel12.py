"""Refine a pinned coarse residual profile by exact colored contraction kernels."""
import argparse,collections,hashlib,json,pathlib,random,subprocess
import collect
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
p=argparse.ArgumentParser();p.add_argument('input',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--input-sha256',required=True);a=p.parse_args();assert sha(a.input)==a.input_sha256 and not a.output.exists();old=read(a.input);records=[r for group in old['groups'].values()for r in group];native=H/'descriptor12_kernel';b=read(native.with_suffix('.build.json'));assert sha(native)==b['binary_sha256'] and sha(H/'kernel_colors.hpp')==b['header_sha256'] and sha(H/'descriptor12_kernel.cpp')==b['source_sha256']
proc=subprocess.run([str(native.resolve())],input=''.join(' '.join(map(str,[12,*r['words']]))+'\n'for r in records),text=True,capture_output=True,check=True,timeout=600);reports=list(map(json.loads,proc.stdout.splitlines()));assert len(records)==len(reports)
groups=collections.defaultdict(list);descriptors={};coarse={}
for key,rr in old['groups'].items():
 for r in rr:coarse[json.dumps(r,sort_keys=True)]=key
for record,report in zip(records,reports,strict=True):
 descriptor=[coarse[json.dumps(record,sort_keys=True)],report['descriptor']];key=hashlib.sha256(encode([12,descriptor])).hexdigest();assert key not in descriptors or descriptors[key]==descriptor;descriptors[key]=descriptor;groups[key].append(record)
chosen=list(range(0,len(records),max(1,len(records)//24)))[:24];probes=[]
for i in chosen:
 basis=[1<<j for j in range(12)];rng=random.Random(7312+i)
 for _ in range(48):x,y=rng.sample(range(12),2);basis[x]^=basis[y]
 probes.append(collect.abstract_image(12,records[i]['words'],basis))
test=subprocess.run([str(native.resolve())],input=''.join(' '.join(map(str,[12,*w]))+'\n'for w in probes),text=True,capture_output=True,check=True,timeout=120);assert list(map(json.loads,test.stdout.splitlines()))==[reports[i]for i in chosen]
out=dict(old,groups=dict(groups),descriptors=descriptors,schema='d2-unit30-q12-kernel-descriptor-profile-v1',coarse_profile_sha256=a.input_sha256,random_kernel_basis_replays=len(chosen),kernel_evidence={str(p.resolve().relative_to(D)):sha(p)for p in [a.input,H/'profile_kernel12.py',H/'kernel_colors.hpp',H/'descriptor12_kernel.cpp',native,native.with_suffix('.build.json')]});a.output.write_bytes(encode(out));print(json.dumps(dict(records=len(records),old_groups=len(old['groups']),new_groups=len(groups),spanning_point_histogram=dict(collections.Counter(r['spanning_points']for r in reports)),sha256=sha(a.output))))
