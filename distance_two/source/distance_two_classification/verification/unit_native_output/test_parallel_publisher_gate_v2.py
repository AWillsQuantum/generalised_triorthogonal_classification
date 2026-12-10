"""Genuine fallback publisher admission and coherent-source controls; no full sector claim."""
import argparse,copy,hashlib,json,pathlib
import fallback_publisher_admission_v2 as admission
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--parallel',type=pathlib.Path,required=True);p.add_argument('--manifest',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 old=H/'early28-fallback-control/fallback/resolution.json';original=json.loads(old.read_bytes());parallel=json.loads(a.parallel.read_bytes());pin=sha(a.manifest)
 old_admission=admission.authenticate(original);new_admission=admission.authenticate(parallel,a.manifest,pin)
 assert old_admission['scheme']=='frozen-original-fallback-publisher-v1'and new_admission['scheme']=='explicit-reviewed-parallel-fallback-publisher-v2'
 assert (old.parent/original['records']['file']).read_bytes()==(a.parallel.parent/parallel['records']['file']).read_bytes()
 rejected=[]
 def bad(name,mutate,manifest=a.manifest,digest=pin):
  value=copy.deepcopy(parallel);mutate(value)
  try:admission.authenticate(value,manifest,digest)
  except(ValueError,KeyError):rejected.append(name)
  else:raise AssertionError('Accepted '+name)
 bad('missing-explicit-authority',lambda x:None,None,None)
 bad('wrong-manifest-pin',lambda x:None,a.manifest,'0'*64)
 bad('unknown-verifier',lambda x:x.update(verifier_sha256='0'*64))
 bad('changed-original-publisher',lambda x:x.update(original_verifier_sha256='0'*64))
 bad('wrong-receipt-manifest',lambda x:x.update(publisher_manifest_sha256='0'*64))
 bad('changed-source-map',lambda x:x['source_sha256'].update({'verification/frontier30/fallback11/publish_parallel_v2.py':'0'*64}))
 bad('changed-native-binary',lambda x:x['parallel_execution'].update(native_worker_sha256='0'*64))
 bad('changed-solver-receipt',lambda x:x.update(solver_receipt_sha256='0'*64))
 bad('changed-physical-database',lambda x:x.update(per_ordinal_basis_database_sha256='0'*64))
 bad('unbounded-workers',lambda x:x['parallel_execution'].update(workers=65))
 bad('overcommitted-memory',lambda x:x['parallel_execution'].update(total_memory_mib=1))
 bad('missing-memory-enforcement',lambda x:x['parallel_execution'].update(address_space_cap=False,resident_memory_monitor=False))
 release=json.loads(a.manifest.read_bytes());release['source_sha256']['verification/frontier30/fallback11/anchor_resource.py']='0'*64;changed=a.output/'wrong-source-manifest.json';changed.write_text(json.dumps(release)+'\n')
 bad('coherently-rebound-source-manifest',lambda x:x.update(publisher_manifest_sha256=sha(changed),source_sha256=release['source_sha256']),changed,sha(changed))
 # Restore the exact original gate text; only optional verifier admission differs.
 text=(H/'certify_sector_parallel_v2.py').read_text()
 text=text.replace(" from fallback_publisher_admission_v2 import authenticate as authenticate_fallback_publisher\n need(sha(H/'certify_sector.py')=='2fc7ff2de062ce5824159c7788a87ca029c63d87fbc73e179a73b0f54eb51231','Frozen original sector gate changed')\n",'')
 text=text.replace(" p.add_argument('--fallback-publisher-manifest',type=pathlib.Path)\n p.add_argument('--fallback-publisher-manifest-sha256')\n",'')
 text=text.replace("\n publisher_admission=authenticate_fallback_publisher(fallback,a.fallback_publisher_manifest,a.fallback_publisher_manifest_sha256)",'')
 text=text.replace("and bool(publisher_admission)","and fallback['verifier_sha256']==sha(ROOT/'verification/frontier30/fallback11/publish.py')")
 text=text.replace('inputs=inputs,evidence=evidence,publisher_admission=publisher_admission,source_sha256=','inputs=inputs,evidence=evidence,source_sha256=')
 assert text==(H/'certify_sector.py').read_text()
 result=dict(schema='d2-q11-parallel-publisher-sector-admission-controls-v1',status='PASS',scope='Actual28-physical-flag fallback evidence, original-vs-parallel byte equality and source/metadata faults. No complete physical or output sector is fabricated.',records=parallel['unsupported_physical'],classes=parallel['records']['classes'],fresh_graph_anchors=parallel['independently_replayed_pairing_graph_anchors'],original_fallback_sha256=sha(old),parallel_fallback_sha256=sha(a.parallel),publisher_manifest_sha256=pin,original_gate_scientific_body_unchanged=True,rejected=rejected,sources={n:sha(H/n)for n in('certify_sector.py','certify_sector_parallel_v2.py','fallback_publisher_admission_v2.py','test_parallel_publisher_gate_v2.py')},admitted= new_admission)
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(status='PASS',faults=len(rejected))))
if __name__=='__main__':main()
