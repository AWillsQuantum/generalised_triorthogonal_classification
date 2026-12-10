"""Adversarial exact witness/report binding controls, without a full-domain claim."""
import copy,gzip,hashlib,json,pathlib,types
import certify_sector as gate
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 out=H/'sector-witness-gate-controls';out.mkdir(exist_ok=False)
 gp=H/'collect-multiplatform-controls/groups/groups.json';g=json.loads(gp.read_bytes());planpath=H/'pilot-plan.json';plan=json.loads(planpath.read_bytes());reportpath=H/'multiplatform-export-v2-controls/frontier.jsonl.gz.report.json';report=json.loads(reportpath.read_bytes());frontier=reportpath.with_name('frontier.jsonl.gz')
 a=types.SimpleNamespace(groups_sha256=sha(gp),plan_sha256=sha(planpath),proof_sha256=plan['producer_proof_sha256'],campaigns_sha256=g['authority']['normalization_campaigns_sha256'],prior_sha256=sha(H/'prior_registry/retained/manifest.json'),fallback_sha256=sha(H/'multiplatform-export-controls/fallback.json'),frontier=frontier,frontier_sha256=sha(frontier))
 old=[json.loads(s)for s in(H/'prior_registry/retained/prior.jsonl').read_text().splitlines()];old_ids={r['output_id']for r in old};allowed={r['range_id']:(None,r['normalization_identity_sha256'],r['normalization_receipt_sha256'])for r in g['range_receipts']};starts=[r['first']for r in plan['ranges']]
 rows=[]
 with gzip.open(frontier,'rt')as f:
  for i,line in enumerate(f):
   if i<44707:continue
   row=json.loads(line);gate.validate_bounded_witness(row,row['output_words'],row['witness']['physical_index'],plan,allowed,g,a,old_ids,starts);rows.append(row)
 assert len(rows)==973
 counts=[report[k]for k in('output_classes','new_bounded_classes','known_bounded_classes','new_fallback_classes','known_fallback_classes')];gate.validate_export_report(report,g,a,*counts)
 rejected=[]
 def reject(name,call):
  try:call()
  except ValueError:rejected.append(name)
  else:raise AssertionError('Invalid authority accepted: '+name)
 reference=rows[0]
 for key,value in [('kind','unproved'),('normalization_identity_sha256','0'*64),('normalization_range_id',999),('normalization_receipt_sha256','0'*64),('normalization_campaigns_sha256','0'*64),('grouping_sha256','0'*64),('column_order','30..1'),('physical_input_sha256','0'*64),('physical_proof_sha256','0'*64),('normalization_plan_sha256','0'*64)]:
  row=copy.deepcopy(reference);row['witness'][key]=value
  reject('witness-'+key,lambda:gate.validate_bounded_witness(row,reference['output_words'],reference['witness']['physical_index'],plan,allowed,g,a,old_ids,starts))
 row=copy.deepcopy(reference);row['canonicalization']='another-scheme';reject('canonicalization',lambda:gate.validate_bounded_witness(row,reference['output_words'],reference['witness']['physical_index'],plan,allowed,g,a,old_ids,starts))
 for key,value in [('exporter_sha256','0'*64),('schema','other'),('complete_physical_domain',True),('output_condition','nonalternating'),('prior_classes_retained',44706)]:
  rec=copy.deepcopy(report);rec[key]=value;reject('report-'+key,lambda:gate.validate_export_report(rec,g,a,*counts))
 rec=copy.deepcopy(report);rec['sources'][next(iter(rec['sources']))]='0'*64;reject('report-input-pin',lambda:gate.validate_export_report(rec,g,a,*counts))
 result=dict(status='PASS',schema='d2-unit11-sector-witness-report-controls-v1',positive_real_witnesses=973,exact_source_platform_links=True,rejected=rejected,scope='Component admission checks on genuine incomplete-cohort data; main complete-sector gate still rejects this entire corpus.',sources={n:sha(H/n)for n in('certify_sector.py','export_multiplatform_frontier_v2.py','test_sector_witness_gates.py')})
 (out/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
