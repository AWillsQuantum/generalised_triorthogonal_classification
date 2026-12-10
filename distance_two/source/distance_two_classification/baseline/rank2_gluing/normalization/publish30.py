"""Seal complete rank-two n30 Pareto coverage, retaining distinct census semantics."""
import argparse, csv, gzip, hashlib, json, pathlib, shutil, sys
H=pathlib.Path(__file__).resolve().parent;D=H.parents[2]
sys.path.insert(0,str(D/'baseline/indexed_domain'));from json_stream import Parser
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('frontier',type=pathlib.Path);p.add_argument('--frontier-pin',required=True);p.add_argument('--independent-audit',type=pathlib.Path,required=True);p.add_argument('--independent-audit-pin',required=True);p.add_argument('--input',type=pathlib.Path,action='append',required=True);p.add_argument('output',type=pathlib.Path);a=p.parse_args();assert __debug__ and not a.output.exists()
 assert sha(a.frontier/'publication.json')==a.frontier_pin and sha(a.independent_audit)==a.independent_audit_pin;pub=read(a.frontier/'publication.json');audit=read(a.independent_audit)
 assert pub['status']==audit['status']=='PASS'and pub['complete_all_nonalternating_rank2']and audit['complete_all_nonalternating_rank2']
 assert audit['publication_sha256']==a.frontier_pin and audit['frontier_sha256']==pub['frontier_sha256']==sha(a.frontier/'frontier.json.gz')
 assert not pub['missing_logical_levels']and not pub['missing_normalization_parts']and not pub['unresolved_fallback_records']
 evidence={}
 def pin(path,expected=None):
  path=path.resolve();digest=sha(path);assert expected is None or digest==expected;evidence[str(path.relative_to(D))]=digest;return read(path)
 domainpath=D/'data/rank2-maximal-seeds30.json';domain=pin(domainpath,'32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a');assert domain['status']=='PASS'
 for rel,digest in domain['evidence'].items():pin(D/rel,digest)if rel.endswith('.json')else evidence.setdefault(rel,sha(D/rel));assert sha(D/rel)==digest
 native_builds={}
 for name in('build','build-engaging'):
  native=D/'baseline/rank2_gluing/projective_native'/name/'worker';buildpath=native.with_suffix('.build.json');build=pin(buildpath);assert sha(native)==build['binary_sha256'];evidence[str(native.relative_to(D))]=sha(native)
  for rel,digest in build['inputs']['sources'].items():assert sha(D.parent/rel)==digest
  native_builds[sha(native)]=sha(buildpath)
 cross=pin(D/'baseline/rank2_gluing/projective_native/build-engaging/crosshost.json');assert cross['status']=='PASS'and native_builds[cross['native_sha256']]==cross['native_build_sha256']
 full_raw={};input_pins={};source_records=0
 for folder in a.input:
  m=pin(folder/'manifest.json');digest=sha(folder/'manifest.json');assert digest in{v['input_manifest_sha256']for v in pub['cohort_evidence'].values()};assert digest not in input_pins;input_pins[digest]=str(folder.resolve().relative_to(D));source_records+=m['physical_records']
  for lev in m['levels'].values():
   proof=pin(D/lev['proof_path'],lev['proof_sha256']);assert native_builds[proof['inputs']['native_sha256']]==proof['inputs']['native_build_sha256']
  for rel,digest in m['independent_raw_audits'].items():
   v=pin(D/rel,digest);assert v['status']=='PASS'and v['seed_domain_sha256']==sha(domainpath)and v['source_sha256']==sha(D/'verification/rank2_gluing/audit_union.py')
   if{k['k']for k in v['levels']}==set(range(4,14)):
    h=v['check_space_id']
    if h in full_raw:assert full_raw[h]['flags']==v['flags']
    full_raw[h]=dict(path=rel,sha256=digest,flags=v['flags'],levels=v['levels'])
 assert set(input_pins)=={v['input_manifest_sha256']for v in pub['cohort_evidence'].values()}
 assert set(full_raw)=={g['check_space_id']for g in domain['groups']}and sum(v['flags']for v in full_raw.values())==source_records
 lanes={}
 for site in('engaging_rank2','perlmutter_rank2'):
  path=D/f'baseline/projective_intervals/domain30/{site}.json';v=pin(path)
  for g in v['groups']:
   for task in g['tasks']:assert task['index']not in lanes;lanes[task['index']]=task
 unit=pin(D/'results/n30-rank2-unit-containing-pareto-exclusions.json');empty=pin(D/'analysis/rank2-fibre-exclusions30.json')
 assert unit['status']=='PASS'and unit['unconditional_no_new_length30_frontier_points']and not unit['requires_earlier_inventory_complete_for_this_exclusion']
 scope_fields=('domain_sha256','index_manifest_sha256','proof_manifest_sha256')
 assert all(unit[x]==empty[x]==domain[x]for x in scope_fields)
 classified={};counts={}
 for g in domain['groups']:
  levels={v['k']:v for v in full_raw[g['check_space_id']]['levels']}
  for t in g['tasks']:
   assert t==lanes[t['index']]and t['k']in levels;classified[t['index']]=dict(task=t,nonalternating_complete_level_proof_sha256=levels[t['k']]['proof_sha256'],nonalternating_orbits=levels[t['k']]['orbits'],alternating='strictly_dominated_by_unit_protocol_at_length_at_most28')
 counts['complete_nonalternating_plus_alternating_dominance']=len(classified)
 for g in unit['groups']:
  for t in g['tasks']:assert t==lanes[t['index']]and t['index']not in classified;classified[t['index']]=dict(task=t,conclusion='all_nonzero_outputs_strictly_dominated_at_length_at_most28')
 counts['unit_containing_dominance']=unit['task_count']
 empty_ids=set(domain['projectively_empty_h'])
 for entry in empty['entries']:
  t=entry['task']
  if t['check_space_id']not in empty_ids:continue
  assert t==lanes[t['index']]and t['index']not in classified and entry['conclusion']=='no_projective_candidates';classified[t['index']]=dict(task=t,conclusion='no_projective_candidates',reasons=entry['reasons'])
 assert classified.keys()==lanes.keys()and len(lanes)==153;counts['no_projective_candidates']=len(lanes)-sum(counts.values())
 for rel in('verification/alternating_reduction/PROOF.md','verification/alternating_reduction/STRICT_EVEN.md','verification/rank2_gluing/INDEPENDENT_PROOF_CHECKLIST.md','verification/rank2_gluing/width-exact-independent-math-review.json','verification/rank2_gluing/normalization-fault-controls/audit.json','verification/rank2_gluing/normalization-replay-build-sections.json','verification/rank2_gluing/original-n30-alias-independent-audit.json','verification/rank2_gluing/normalization-q12-sector-crosscheck.json'):
  path=D/rel;evidence[rel]=sha(path)
 pin(a.frontier/'publication.json',a.frontier_pin);pin(a.independent_audit,a.independent_audit_pin)
 temp=a.output.with_name(a.output.name+'.building');assert not temp.exists();temp.mkdir(parents=True);shutil.copy2(a.frontier/'frontier.json.gz',temp/'frontier.json.gz')
 rows=0;intrinsic={};q12_ids=set()
 with gzip.open(a.frontier/'frontier.json.gz','rt')as f,(temp/'frontier.csv').open('w',newline='')as out:
  writer=csv.writer(out);writer.writerow(['output_id','distance','input_T','N','w','intrinsic_dimension','physical_logical_dimension','check_space','source_index']);parser=Parser(f);parser.expect('{');assert parser.value()=='protocols';parser.expect(':')
  for row in parser.array():
   q=row['intrinsic_k'];writer.writerow([row['output_id'],2,30,row['N'],row['w'],q,row['k'],row['source_level'].rsplit('-k',1)[0],row['source_index']]);rows+=1;intrinsic[q]=intrinsic.get(q,0)+1
   if q==12:q12_ids.add(row['output_id']);assert(row['N'],row['w'])==(14,13)
  # The independent audit already parses the complete immutable JSON to EOF.
 assert rows==pub['output_classes']==audit['physical_witnesses']and len(q12_ids)==99
 previous=pin(D/'results/rank2-intrinsic12-v1/frontier.json');assert q12_ids=={r['output_id']for r in previous['protocols']}
 with(temp/'frontier.csv').open('rb')as f,(temp/'frontier.csv.gz').open('wb')as g:
  with gzip.GzipFile(filename='',mode='wb',fileobj=g,mtime=0)as z:shutil.copyfileobj(f,z)
 (temp/'task-coverage.json').write_bytes(encode(dict(schema='d2-rank2-n30-task-coverage-v1',status='PASS',tasks=[classified[i]for i in sorted(classified)],category_counts=counts)))
 certificate=dict(schema='d2-rank2-n30-pareto-certification-v1',status='PASS',exact_distance=2,n=30,r=2,complete_retained_rank2_tasks=True,retained_tasks=len(lanes),check_spaces=16,complete_nonalternating_check_spaces=11,physical_nonalternating_orbits=source_records,output_equivalence='CNOT+S',pareto_objectives=['input_T','N','w'],nonalternating_output_classes=rows,intrinsic_dimensions=intrinsic,category_counts=counts,raw_chain_audits=full_raw,compiled_raw_native_builds=native_builds,input_manifest_pins=input_pins,scientific_domain={k:domain[k]for k in scope_fields},frontier_publication_sha256=a.frontier_pin,independent_frontier_audit_sha256=a.independent_audit_pin,evidence=evidence,files={p.name:sha(p)for p in temp.iterdir()},source_sha256={str(p.relative_to(D)):sha(p)for p in(pathlib.Path(__file__).resolve(),D/'baseline/indexed_domain/json_stream.py')},scope='Complete Pareto coverage of all retained length30 rank-two tasks. The rows give exact output minima within the nonalternating rank-two sector at n30; final cross-rank and shorter-length Pareto merging remains separate. All alternating nonzero outputs strictly reduce to projective distance2 unit witnesses at length at most28. No full isotropic census, contiguous completion through30, or deletion of earlier output IDs is claimed.')
 (temp/'certification.json').write_bytes(encode(certificate));temp.replace(a.output);print(json.dumps(dict(status='PASS',tasks=len(lanes),outputs=rows,physical_flags=source_records,certification_sha256=sha(a.output/'certification.json'))))
if __name__=='__main__':main()
