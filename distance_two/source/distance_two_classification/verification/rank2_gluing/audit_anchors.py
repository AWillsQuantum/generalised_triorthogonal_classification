"""Independently replay original rank-two anchor identities and physical bases."""
import argparse,hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'verification/projective_nonunit'));from audit30_bridge_independent import replay
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--q',type=int,choices=(11,12),required=True);p.add_argument('--targets',type=Path,required=True);p.add_argument('--folder',type=Path,action='append',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();assert not a.output.exists()
 targets=read(a.targets);assert targets['status']=='PASS'
 binaries={}
 for directory in ('build-local','build-engaging','build-perlmutter'):
  path=D2/'baseline/length30_31'/directory/'tensor-worker-length31'
  if not path.exists():continue
  build=read(path.with_suffix('.build.json'));assert sha(path)==build['binary_sha256']
  for name,digest in build['inputs']['sources'].items():assert sha(D2.parent/name)==digest
  binaries[sha(path)]=(path,sha(path.with_suffix('.build.json')))
 anchors={};receipts={};replicas=0
 for folder in map(Path.resolve,a.folder):
  assert not (folder/'NOT_ADMITTED.json').exists()
  for path in sorted(folder.glob('anchor-*.json')):
   doc=read(path);i=doc['target']['index'];target=targets['targets'][i];identity=doc['identity']
   assert doc['schema']==f'd2-original-rank2-q{a.q}-anchor-v1' and doc['target']==target
   assert identity['targets_sha256']==sha(a.targets)
   binary,build_hash=binaries[identity['binary_sha256']];assert identity['build_sha256']==build_hash
   driver='anchors.py'if a.q==12 else'fallback11.py';assert set(identity['source_sha256'])=={driver,'process_control.py','resource_runner.py'}
   for name,digest in identity['source_sha256'].items():assert sha(D2/'baseline/rank2_anchors'/name)==digest
   binding=target['seed_binding'];seedpath=D2/binding['proof'];assert sha(seedpath)==binding['proof_sha256'];seed=read(seedpath)
   raw=target['raw'];assert seed['raw_candidates'][binding['index']]==raw and raw['k']==raw['intrinsic_k']==a.q
   result=doc['result'];words=result['output_words'];scheme='line-product-graph-v2'if a.q==12 else'pairing-product-graph-v1'
   assert result['intrinsic_k']==a.q and result['canonicalization']==scheme
   tag=str(a.q)+'_'+''.join(f'{v:016x}'for v in words);replay(raw,tag,result['witness']['basis_in_logical_rows'])
   assert doc['output_id']=='GQ'+tag
   if i in anchors:assert anchors[i]==doc['output_id'];replicas+=1
   else:anchors[i]=doc['output_id']
   receipts[str(path.relative_to(D2))]=sha(path)
 result=dict(schema='d2-rank2-original-anchors-independent-audit-v1',status='PASS',q=a.q,targets_sha256=sha(a.targets),complete_target_interval=len(anchors)==len(targets['targets']),target_count=len(targets['targets']),verified_targets=len(anchors),verified_replicas=replicas,distinct_output_ids=len(set(anchors.values())),missing_targets=sorted(set(range(len(targets['targets'])))-set(anchors)),output_ids=anchors,receipts=receipts,compiled={digest:dict(binary=str(path.relative_to(D2)),build_sha256=build)for digest,(path,build)in binaries.items()},source_sha256={str(path.relative_to(D2)):sha(path)for path in(Path(__file__).resolve(),D2/'verification/projective_nonunit/audit30_bridge_independent.py')},scope='Each admitted direct original key has its exact target, native binary/build/source closure, seed matrix and physical basis independently replayed. Missing target indices are explicit; this is not a descendant census.')
 a.output.write_text(json.dumps(result,indent=2)+'\n');print(result['verified_targets'],result['missing_targets'],flush=True)

if __name__=='__main__':main()
