"""Fail-closed admission controls; all fabricated seals remain test fixtures."""
import hashlib,json,pathlib
import union_contract as C
H=pathlib.Path(__file__).resolve().parent
def main():
 out=H/'gate-controls';assert not out.exists();out.mkdir();plan=H/'partial-plan.json';pin=C.sha(plan);v=C.read(plan);results=[]
 def reject(label,p,h,partial):
  try:C.load_plan(p,h,partial)
  except(Exception)as e:results.append(dict(case=label,rejected=True,error=type(e).__name__));return
  raise AssertionError('Invalid admission accepted: '+label)
 reject('production_requires_all_four_certificates',plan,pin,False)
 reject('wrong_external_plan_pin',plan,'0'*64,True)
 for role,payload,format in[
  ('alternating10',dict(status='PASS',sector_complete_through30=False),'q10_official_minima'),
  ('alternating11',dict(schema='d2-alternating11-through30-sector-certification-v1',status='PASS',complete_within_stated_sector=False),'jsonl_gz')]:
  folder=out/role;folder.mkdir();cert=folder/'UNADMITTED-fixture.json';cert.write_text(json.dumps(payload)+'\n');case=dict(v,sectors=v['sectors']+[dict(role=role,certificate=str(cert.relative_to(C.D)),certificate_sha256=C.sha(cert),format=format,file='nonexistent.jsonl.gz')]);p=folder/'plan.json';p.write_text(json.dumps(case)+'\n');reject(role+'_incomplete_cohort_cannot_be_promoted',p,C.sha(p),True)
 report=dict(status='PASS',cases=results,source_sha256={str(p.relative_to(C.D)):C.sha(p)for p in[pathlib.Path(__file__).resolve(),pathlib.Path(C.__file__).resolve()]},scope='Admission rejection controls only. Deliberately incomplete fixture certificates are not scientific evidence or production publications. All invalid cases reject before output stream creation.')
 (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(C.sha(out/'audit.json'))
if __name__=='__main__':main()
