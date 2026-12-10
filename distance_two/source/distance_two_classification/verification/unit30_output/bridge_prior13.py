"""Lift each issued n28 intrinsic13 label to an explicit global canonical alias."""
from pathlib import Path
import json,sys
H=Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification/unit_mid/output'));import collect
import algebra
sha=collect.sha;read=collect.read;encode=collect.encode

def solve(rows,target):
 pivots={}
 for j,value in enumerate(rows):
  coeff=1<<j
  while value:
   bit=(value&-value).bit_length()-1
   if bit not in pivots:pivots[bit]=(value,coeff);break
   row,c=pivots[bit];value^=row;coeff^=c
 result=0
 while target:
  bit=(target&-target).bit_length()-1;row,c=pivots[bit];target^=row;result^=c
 return result

priorpath=D/'results/unit-high28-v1/identity.json';oldreceiptpath=D/'results/unit-high28-v1/unit-high-task-001101.json'
assert sha(priorpath)=='d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7'
prior=read(priorpath);oldreceipt=read(oldreceiptpath);assert oldreceipt['identity_sha256']==sha(priorpath)
rawpath=D/'verification/selfdual-seeds/n28/q13-raw.jsonl';assert sha(rawpath)==prior['raw_sha256'];raw=[json.loads(s)for s in rawpath.open()];raw.pop()
direct=D/'results/engaging/descent-773e90f614396ee6-protocol-n28/direct-q13';inputs=read(direct/'inputs.json');assert inputs['raw_sha256']==sha(rawpath)
buildpath=D/'baseline/length30_31/build-engaging/tensor-worker-length31.build.json';build=read(buildpath);assert inputs['build_sha256']==sha(buildpath) and inputs['tensor_sha256']==build['binary_sha256']==sha(buildpath.with_name('tensor-worker-length31'))
for f,h in build['inputs']['sources'].items():assert sha(D.parent/f)==h
anchors={};files={}
for i,row in enumerate(raw):
 p=direct/f'{i:08}.json';a=read(p);q=row['intrinsic_k'];basis=a['witness']['basis_in_logical_rows'];assert a['intrinsic_k']==q and a['canonicalization']==('line-product-graph-v2'if q>=12 else 'pairing-product-graph-v1')
 assert len(basis)==collect.rank(basis)==q and all(0<x<1<<13 for x in basis)
 assert collect.physical_words([collect.combine(row['logical_rows'],b)for b in basis])==a['output_words'];anchors[i]=a;files[str(p.relative_to(D))]=sha(p)
classes={};used=set()
for label,entry in prior['classes'].items():
 members=entry['physical_indices'];aliases={'GQ13_'+''.join(f'{x:016x}'for x in anchors[i]['output_words'])for i in members};assert len(aliases)==1
 legacy=aliases.pop();assert legacy not in used;used.add(legacy);assert set(entry['legacy_aliases'])<=set([legacy]);i=members[0];a=anchors[i]
 old_basis=oldreceipt['basis_witnesses'][str(i)];assert collect.rank(old_basis)==13 and len(old_basis)==13
 assert collect.physical_words([collect.combine(raw[i]['logical_rows'],b)for b in old_basis])==entry['output_words']
 transform=[solve(old_basis,b)for b in a['witness']['basis_in_logical_rows']];assert algebra.image(13,entry['output_words'],transform)==a['output_words']
 classes[entry['output_id']]=dict(prior_label=label,primary_id=entry['output_id'],primary_words=entry['output_words'],legacy_id=legacy,legacy_words=a['output_words'],basis_primary_to_legacy=transform,physical_indices=members,anchor_index=i)
assert len(classes)==135 and sum(len(v['physical_indices'])for v in classes.values())==148
report=dict(schema='d2-explicit-global-alias-bridge-v1',passed=True,intrinsic_dimension=13,prior_identity_sha256=sha(priorpath),prior_receipt_sha256=sha(oldreceiptpath),raw_sha256=sha(rawpath),direct_inputs_sha256=sha(direct/'inputs.json'),direct_build_sha256=sha(buildpath),legacy_witness_files=files,source_sha256=sha(__file__),algebra_sha256=sha(H/'algebra.py'),physical_replay_sha256=sha(D/'verification/unit_mid/output/collect.py'),classes=classes,scope='Each listed immutable prior primary ID now has an explicit globally canonical GQ13 alias with a replayed invertible basis. This lifts exactly these135issued labels globally; it does not promote arbitrary finite-sector descriptor labels. Previous finite receipts remain unchanged. All future generic receipts must translate through this pinned bridge.')
out=H/'prior13-global-aliases.json';assert not out.exists();out.write_bytes(encode(report));print(json.dumps(dict(passed=True,classes=len(classes),finite_ids_lifted=sum(k.startswith('FQ')for k in classes),sha256=sha(out))))
