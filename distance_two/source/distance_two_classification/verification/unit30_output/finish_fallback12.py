"""Combine positive maps and exact graph anchors into a complete finite residual partition."""
import argparse,collections,hashlib,json,pathlib
import collect,algebra
from prepare13 import solve
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];sha=collect.sha;read=collect.read;encode=collect.encode
p=argparse.ArgumentParser();p.add_argument('output',type=pathlib.Path);p.add_argument('--profile-sha256',required=True);p.add_argument('--equivalence-sha256',required=True);a=p.parse_args();assert not a.output.exists()
pp=H/'fallback12-kernel-profile.json';ep=H/'fallback12-kernel-equivalence.json';assert sha(pp)==a.profile_sha256 and sha(ep)==a.equivalence_sha256;profile=read(pp);prior=read(ep);assert profile['passed']and profile['complete_physical_part_coverage']and prior['complete_profile']
audit=read(H/'full12-normalization-audit/audit.json');assert audit['passed']and audit['complete_normalization_coverage'];fallbacks=read(H/'full12-normalization-audit/fallbacks.json');assert sha(H/'full12-normalization-audit/fallbacks.json')==audit['fallbacks_sha256']
expected_physical={x['index']for x in fallbacks if x['kind']=='physical'};expected_prior={x['output_id']for x in fallbacks if x['kind']=='registry'}
buildp=H/'kernel_graph12.build.json';build=read(buildp);assert sha(H/'kernel_graph12')==build['binary_sha256']and sha(H/'kernel_graph12.cpp')==build['source_sha256']and sha(H/'kernel_colors.hpp')==build['header_sha256'];anchors={};anchor_files={}
for path in (H/'kernel-graph12-cache').glob('*.json'):
 v=read(path);i=v['identity'];assert i['q']==12 and i['native_sha256']==build['binary_sha256']and i['build_sha256']==sha(buildp);b=v['answer']['basis'];assert len(b)==collect.rank(b)==12 and algebra.image(12,i['words'],b)==v['answer']['words'];anchors[tuple(i['words'])]=v['answer'];anchor_files[str(path.relative_to(D))]=sha(path)
def replay(record,basis,target):
 assert len(basis)==collect.rank(basis)==12 and all(0<x<4096 for x in basis)
 words=collect.physical_words([collect.combine(record['physical_rows'],v)for v in basis])if record['kind']=='physical'else algebra.image(12,record['words'],basis)
 assert words==target
output=[];seen_physical=set();seen_prior=set();split_buckets=[]
for group in prior['groups']:
 desc=group['descriptor_sha256'];members=group['members'];assert [m['record']for m in members]==profile['groups'][desc];oldref=group['reference'];unresolved=[m for m in members if not m['found']];subgroups=collections.defaultdict(list)
 if unresolved:
  refanchor=anchors[tuple(oldref['words'])];refkey=tuple(refanchor['words'])
  for m in members:
   key=refkey if m['found']else tuple(anchors[tuple(m['record']['words'])]['words']);subgroups[key].append(m)
 else:subgroups[None]=members
 if len(subgroups)>1:split_buckets.append(dict(descriptor_sha256=desc,canonical_words=[list(k)for k in subgroups]))
 for graphkey,submembers in subgroups.items():
  is_refgroup=not unresolved or graphkey==refkey;reference=oldref if is_refgroup else next((m['record']for m in submembers if m['record']['kind']=='prior'),submembers[0]['record'])
  maps=[]
  for m in submembers:
   record=m['record']
   if m['found']:
    assert is_refgroup;basis=m['basis_to_reference'];method='positive-search-explicit-basis'
   else:
    left=anchors[tuple(record['words'])];right=anchors[tuple(reference['words'])];assert left['words']==right['words'];basis=[collect.combine(left['basis'],solve(right['basis'],1<<j))for j in range(12)];method='exact-graph-anchor-explicit-basis'
   replay(record,basis,reference['words']);maps.append(dict(record=record,basis_to_reference=basis,method=method))
   if record['kind']=='physical':assert record['index']not in seen_physical;seen_physical.add(record['index'])
   else:assert record['output_id']not in seen_prior;seen_prior.add(record['output_id'])
  assert sum(m['record']['kind']=='prior'for m in maps)<=1
  label=hashlib.sha256(encode([12,desc,list(graphkey)if len(subgroups)>1 else None])).hexdigest();output.append(dict(class_label=label,kernel_descriptor_sha256=desc,graph_separator_words=list(graphkey)if len(subgroups)>1 else None,reference=reference,members=maps))
assert seen_physical==expected_physical and seen_prior==expected_prior and len(seen_physical)==1078 and len(seen_prior)==24
report=dict(schema='d2-unit30-alternating12-complete-finite-residual-equivalence-v1',passed=True,complete_output_resolution=True,groups=output,physical_records=len(seen_physical),prior_records=len(seen_prior),split_descriptor_buckets=split_buckets,anchor_files=anchor_files,evidence={str(p.resolve().relative_to(D)):sha(p)for p in[pp,ep,H/'full12-normalization-audit/audit.json',H/'full12-normalization-audit/fallbacks.json',H/'finish_fallback12.py',H/'kernel_graph12',buildp,H/'kernel_graph12.cpp',H/'kernel_colors.hpp',H/'collect.py',H/'algebra.py',H/'prepare13.py',H/'kernel-refinement-kernel-review.json']},scope='All unsupported nondegenerate unit30/k12 physical outputs plus every unsupported prior intrinsic12 ID. Full numerical invariant descriptors separate buckets; any further splits have faithful exact spanning-graph canonical separators. Every member has an independently replayed invertible map to its class reference. Finite-sector scope is alternating intrinsic12 through31, subject to the separately pinned completeness/shortening theorem.')
a.output.write_bytes(encode(report));print(json.dumps(dict(passed=True,classes=len(output),physical_records=len(seen_physical),prior_records=len(seen_prior),split_buckets=len(split_buckets),sha256=sha(a.output))))
