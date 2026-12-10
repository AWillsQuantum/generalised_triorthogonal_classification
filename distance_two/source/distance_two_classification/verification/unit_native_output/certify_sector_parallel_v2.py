"""Admit the complete alternating intrinsic-11 Pareto sector through length30.

This gate requires a complete physical corpus, all source-bound normalization
intervals, complete exact fallback resolution and preservation of the entire
certified prior registry. Positive cohorts cannot satisfy its premises.
"""
import argparse,bisect,gzip,hashlib,json,os,pathlib,struct,tempfile
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def read(p):return json.loads(p.read_bytes())
def validate_bounded_witness(row,words,index,plan,allowed,g,a,old_ids,range_starts):
 need(row['output_id']=='NQ11_'+struct.pack('>4Q',*words).hex()and row['output_id']not in old_ids and row['n']==30 and row['output_words']==list(words)and row['canonicalization']=='intrinsic-spanning-graph-1024-v1','New bounded class ID/cost/scheme differs');w=row['witness'];rid=bisect.bisect_right(range_starts,index)-1;need(rid in allowed and index<plan['ranges'][rid]['first']+plan['ranges'][rid]['count'],'Bounded witness outside normalization domain');need(w['kind']=='normalized-unit-physical-record'and w['physical_index']==index and w['physical_input_sha256']==plan['input_sha256']and w['physical_proof_sha256']==a.proof_sha256 and w['normalization_plan_sha256']==a.plan_sha256 and w['normalization_identity_sha256']==allowed[rid][1]and w['column_order']=='1..30'and w['width_proof']=='Unit check: every inclusive cut has width at most k+1 and the last cut attains k+1.','New bounded witness source/kind/schedule differs')
 if g['schema']=='d2-unit-native-multiplatform-output-groups-v1':need(w['normalization_campaigns_sha256']==a.campaigns_sha256 and w['grouping_sha256']==a.groups_sha256 and w['normalization_range_id']==rid and w['normalization_receipt_sha256']==allowed[rid][2],'Bounded representative platform binding differs')

def validate_export_report(export,g,a,rows,new_bounded,known_bounded,new_fallback,known_fallback):
 multi=g['schema']=='d2-unit-native-multiplatform-output-groups-v1';exporter='export_multiplatform_frontier_v2.py'if multi else'export_frontier.py';expected_schema='d2-alternating11-multiplatform-frontier-stream-export-v2'if multi else'd2-alternating11-frontier-stream-export-v1'
 need(export['schema']==expected_schema and export['exporter_sha256']==sha(H/exporter)and len(export['sources'])==3 and set(export['sources'].values())=={a.groups_sha256,a.prior_sha256,a.fallback_sha256},'Exporter source or input authority differs')
 need(export['complete_physical_domain']is g['complete_physical_domain'] and export['complete_for_unsupported_domain']is True and export['not_a_standalone_sector_certificate']is True and export['maximum_length']==30 and export['intrinsic_dimension']==11 and export['output_condition']=='alternating'and export['exact_distance']==2 and export['output_classes']==export['pareto_triples']==rows and export['files'][a.frontier.name]==a.frontier_sha256 and export['prior_classes_retained']==44707 and export['new_bounded_classes']==new_bounded and export['known_bounded_classes']==known_bounded and export['new_fallback_classes']==new_fallback and export['known_fallback_classes']==known_fallback,'Export completion/count/byte binding differs')

def main():
 from fallback_publisher_admission_v2 import authenticate as authenticate_fallback_publisher
 need(sha(H/'certify_sector.py')=='2fc7ff2de062ce5824159c7788a87ca029c63d87fbc73e179a73b0f54eb51231','Frozen original sector gate changed')
 p=argparse.ArgumentParser(description=__doc__)
 for name in('proof','physical_audit','input','plan','campaigns','groups','prior','fallback','frontier','export_report','output'):
  p.add_argument('--'+name.replace('_','-'),type=pathlib.Path,required=True)
 for name in('proof','physical_audit','plan','campaigns','groups','prior','fallback','frontier','export_report'):
  p.add_argument('--'+name.replace('_','-')+'-sha256',required=True)
 p.add_argument('--fallback-publisher-manifest',type=pathlib.Path)
 p.add_argument('--fallback-publisher-manifest-sha256')
 a=p.parse_args();need(not a.output.exists(),'Fresh final certificate required')
 inputs={}
 for name in('proof','physical_audit','plan','campaigns','groups','prior','fallback','frontier','export_report'):
  path=getattr(a,name);digest=getattr(a,name+'_sha256');need(sha(path)==digest,'Changed caller-pinned '+name);inputs[name]=dict(path=str(path.resolve()),sha256=digest)
 proof=read(a.proof);physical=read(a.physical_audit);plan=read(a.plan);g=read(a.groups)
 need(proof['schema']=='d2-projective-distributed-fixed-complete-v1'and proof['complete_projective_unit_sector']is True
      and physical['schema']=='d2-distributed-fixed-independent-v1'and physical['status']=='PASS'and physical['complete_projective_unit_sector']is True
      and physical['proof_sha256']==a.proof_sha256 and (proof['n'],proof['k'],physical['n'],physical['k'])==(30,11,30,11),'Full independently audited length30 unit k11 sector required')
 need(plan['schema']=='d2-unit-native-normalization-plan-v1'and plan['complete_physical_domain']is True
      and plan['producer_proof_sha256']==a.proof_sha256 and plan['independent_ancestry_sha256']==a.physical_audit_sha256
      and (plan['n'],plan['k'])==(30,11),'Wrong complete normalization plan')
 need(g['schema']in('d2-unit-native-output-groups-v1','d2-unit-native-multiplatform-output-groups-v1')
      and g['complete_for_normalization_domain']is True and g['complete_physical_domain']is True
      and(g['n'],g['k'])==(30,11)and g['authority']['plan_sha256']==a.plan_sha256,'Complete exact q11 output grouping required')
 coverage=proof['coverage'];ids=list(range(coverage['global_range_count']));logical=proof['logical_records'];count=logical['records']
 need(coverage['range_ids']==ids and coverage['range_count']==len(ids)and physical['range_ids']==ids
      and physical['index_sha256']==coverage['index_sha256']and physical['ancestry_sha256']==proof['ancestry']['sha256']
      and physical['projective_mass']==proof['projective_mass']==proof['expected_projective_mass'],'Complete physical range/mass authority differs')
 need(proof['check_rows']==[(1<<30)-1]and proof['representative_rule']=='canonical-full-rref-drop-leading-row-unit-v1'
      and logical['bytes_per_record']==44 and logical['encoding']=='big-endian uint32 logical row masks in canonical-key order'
      and logical['sha256']==physical['logical_records_sha256']==plan['input_sha256']
      and physical['canonical_records_sha256']==proof['canonical_records']['sha256']
      and physical['rank_records_sha256']==proof['rank_records']['sha256']
      and count==proof['projective_orbits']==physical['projective_orbits']==plan['records']==g['records']
      and proof['intrinsic_counts']==physical['intrinsic_counts']==g['intrinsic_counts']
      and sum(proof['intrinsic_counts'].values())==count,'Physical records or intrinsic census differ')
 need(g['physical_ordinal_scope']==dict(input_sha256=plan['input_sha256'],producer_proof_sha256=a.proof_sha256),'Grouping physical ordinals differ')
 need(a.input.stat().st_size==44*count,'Wrong physical byte length');end=0;whole=hashlib.sha256()
 with a.input.open('rb')as f:
  for r in plan['ranges']:
   need(r['first']==end and 0<r['count']<=plan['chunk']<=65536,'Normalization ranges have a gap/overlap')
   body=f.read(44*r['count']);need(len(body)==44*r['count']and hashlib.sha256(body).hexdigest()==r['sha256'],'Physical interval bytes differ');whole.update(body);end+=r['count']
  need(end==count and not f.read(1)and whole.hexdigest()==plan['input_sha256'],'Physical whole-stream authority differs')
 # Independently rebuild the exact report-to-range authority across platforms.
 campaigns=read(a.campaigns);need(campaigns['schema']=='d2-unit-native-disjoint-platform-campaigns-v1'and campaigns['plan_sha256']==a.plan_sha256,'Wrong platform campaign inventory')
 if g['schema']=='d2-unit-native-multiplatform-output-groups-v1':need(g['authority']['normalization_campaigns_sha256']==a.campaigns_sha256,'Grouping platform authority differs')
 allowed={};identities=set();source_names=('run.py','resource_exec.py','process_control.py','worker.cpp','normalize_pinned.cpp','build.py','audit.cpp','build_audit.py');source_map={n:sha(H/n)for n in source_names}
 need(source_map['normalize_pinned.cpp']=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc','Unreviewed output identity scheme')
 for entry in campaigns['campaigns']:
  c=a.campaigns.parent/entry['directory'];ih=entry['identity_sha256'];need(ih not in identities and sha(c/'identity.json')==ih,'Repeated/changed execution identity');identities.add(ih);identity=read(c/'identity.json')
  need(identity['schema']=='d2-unit-native-normalization-execution-v1'and identity['plan_sha256']==a.plan_sha256 and identity['input_sha256']==plan['input_sha256']and identity['sources']==source_map,'Platform scientific source or domain changed')
  for claim in entry['reports']:
   rp=c/claim['file'];need(sha(rp)==claim['sha256'],'Completed report changed');report=read(rp)
   need(report['schema']=='d2-unit-native-normalization-shard-v1'and report['identity_sha256']==ih and report['complete_assigned_ranges']is True and 1<=report['shards']<=4096 and 0<=report['shard']<report['shards'],'Invalid completed shard')
   wanted=list(range(report['shard'],len(plan['ranges']),report['shards']));need(report['range_ids']==wanted and [r['range_id']for r in report['receipts']]==wanted,'Shard coverage differs')
   for r in report['receipts']:need(r['range_id']not in allowed,'Overlapping normalization authority');allowed[r['range_id']]=(c,ih,r['sha256'])
 need(sorted(allowed)==list(range(len(plan['ranges'])))and len(g['range_receipts'])==len(plan['ranges']),'Incomplete normalization authority')
 needed_ids=g['authority'].get('normalization_identities_sha256',[g['authority'].get('normalization_identity_sha256')]);need(sorted(identities)==sorted(needed_ids),'Grouping native identity set differs')
 totals=dict(bounded=0,unsupported=0,zero=0,intrinsic_less_than_physical=0);hist={}
 for i,r in enumerate(plan['ranges']):
  c,ih,pin=allowed[i];rp=c/'chunks'/f'{i:09d}.json';bp=rp.with_suffix('.bin');claim=g['range_receipts'][i]
  need(claim['range_id']==i and claim.get('normalization_identity_sha256',ih)==ih and claim['normalization_receipt_sha256']==pin and sha(rp)==pin,'Grouping receipt link differs');rec=read(rp)
  need(rec['schema']=='d2-unit-native-normalization-range-v1'and rec['inputs']==dict(identity_sha256=ih,range_id=i,range=r)and rec['data_sha256']==sha(bp),'Native interval differs')
  replay=rec['independent_replay'];need(replay['status']=='PASS'and(replay['n'],replay['k'],replay['first'],replay['count'])==(30,11,r['first'],r['count']),'Independent tensor/basis replay scope differs')
  for name in totals:totals[name]+=replay[name]
  for q,n in replay['intrinsic_counts'].items():hist[q]=hist.get(q,0)+n
 need(sum(totals.values())==count and hist==g['intrinsic_counts']and totals==dict(bounded=g['bounded_occurrences'],unsupported=g['unsupported'],zero=g['zero'],intrinsic_less_than_physical=g['degenerate_nonzero']),'Independent normalization census differs')
 for name,digest in g['authority']['sources'].items():need(sha(H/name)==digest,'Reviewed exact grouping source changed')
 # Prior identity and strict-shortening premises are separately certified.
 prior=read(a.prior);pp=a.prior.parent/'prior.jsonl';through29=read(ROOT/'results/through29-certification.json')
 need(prior['schema']=='d2-alternating11-prior-retention-v1'and prior['status']=='PASS'and prior['classes']==44707 and prior['N']==prior['w']==12
      and sha(pp)==prior['prior_jsonl_sha256']and through29['status']=='PASS'and through29['complete_within_scope']is True and through29['maximum_input_length']==29
      and through29['evidence']['results/frontier-through29.json']==prior['prior_frontier_sha256']
      and sha(H/'prior_registry/audit.json')==prior['registry_audit_sha256'],'Prior complete registry authority differs')
 reduction=read(ROOT/'verification/alternating_reduction/forced-pair-controls.json');need(reduction['status']=='PASS'and reduction['exact_distance']==2,'Missing strict-even reduction evidence')
 for name in('verification/alternating_reduction/PROOF.md','verification/alternating_reduction/STRICT_EVEN.md'):
  need(sha(ROOT/name)==reduction['evidence'][name],'Reviewed shortening theorem changed')
 fallback=read(a.fallback);fp=a.fallback.parent/fallback['records']['file']
 publisher_admission=authenticate_fallback_publisher(fallback,a.fallback_publisher_manifest,a.fallback_publisher_manifest_sha256)
 need(fallback['schema']=='d2-unit11-exact-fallback-resolution-v1'and fallback['status']=='PASS'and fallback['complete_for_unsupported_domain']is True
      and fallback['groups_sha256']==a.groups_sha256 and fallback['physical_domain']==g['physical_ordinal_scope']and fallback['unsupported_physical']==g['unsupported']
      and sha(fp)==fallback['records']['sha256']and bool(publisher_admission)
      and sha(ROOT/fallback['per_ordinal_basis_database'])==fallback['per_ordinal_basis_database_sha256'],'Complete independently published fallback evidence required')
 # Rebuild expected stream order without materializing the new class universe.
 bounded=a.groups.parent/g['bounded_records']['path'];need(sha(bounded)==g['bounded_records']['sha256']and bounded.stat().st_size==40*g['bounded_classes'],'Bounded full-key stream differs')
 old_ids=set();old_tags={};rows=known_bounded=new_bounded=known_fallback=new_fallback=0;range_starts=[r['first']for r in plan['ranges']]
 with gzip.open(a.frontier,'rt')as stream:
  def next_row():
   nonlocal rows
   line=stream.readline();need(bool(line),'Frontier truncated');r=json.loads(line);need((r['intrinsic_k'],r['d_Z'],r['r'],r['k'],r['N'],r['w'])==(11,2,1,11,12,12),'Incorrect sector costs');rows+=1;return r
  with pp.open()as f:
   for line in f:
    old=json.loads(line);need(old['output_id']not in old_ids and old['normalization_tag']not in old_tags,'Repeated prior identity');old_ids.add(old['output_id']);old_tags[old['normalization_tag']]=old['output_id'];row=next_row();need(all(row[name]==value for name,value in old.items()),'Earlier ID/cost/witness was not retained')
  need(len(old_ids)==44707,'Incomplete earlier class stream');previous=None
  with bounded.open('rb')as f:
   while data:=f.read(40):
    need(len(data)==40 and(previous is None or previous<data[:32]),'Canonical keys are not strictly ordered');previous=data[:32];words=struct.unpack('>4Q',data[:32]);index=int.from_bytes(data[32:],'big');need(any(words)and words[3]<(1<<39)and index<count,'Invalid intrinsic tensor key/witness')
    if 'bounded-'+data[:32].hex()in old_tags:known_bounded+=1;continue
    row=next_row();validate_bounded_witness(row,words,index,plan,allowed,g,a,old_ids,range_starts)
    new_bounded+=1
  fallback_ids=set()
  with fp.open()as f:
   for line in f:
    expected=json.loads(line);label=expected['output_id'];need(label.startswith('GQ11_')and label not in fallback_ids,'Repeated/unknown fallback class scheme');fallback_ids.add(label)
    if label in old_ids:known_fallback+=1;continue
    need(not(set(expected.get('aliases',[]))&old_ids),'Earlier alias lost its primary ID');row=next_row();need(row['n']==30 and all(row[name]==value for name,value in expected.items()),'Published fallback witness/cost differs');new_fallback+=1
  need(not stream.readline(),'Extra or duplicated frontier classes')
 need(known_bounded+new_bounded==g['bounded_classes']and len(fallback_ids)==fallback['records']['classes']and rows==44707+new_bounded+new_fallback,'Final class counts differ')
 export=read(a.export_report);validate_export_report(export,g,a,rows,new_bounded,known_bounded,new_fallback,known_fallback)
 # The two new namespaces are separated by the GL-invariant bounded-selection
 # predicate of the SAME frozen normalizer; unsupported classes use exact old
 # graph IDs. All old aliases survive under their original primary labels.
 evidence={name:sha(ROOT/name)for name in('results/through29-certification.json','verification/alternating_reduction/PROOF.md','verification/alternating_reduction/STRICT_EVEN.md','verification/alternating_reduction/forced-pair-controls.json','verification/unit_native_output/kernel-source-review.json','verification/unit_native_output/prior_registry/audit.json')}
 identity=dict(schema='d2-alternating11-global-output-identity-v1',intrinsic_dimension=11,output_condition='alternating',source_normalizer_sha256=source_map['normalize_pinned.cpp'],prior_registry_sha256=a.prior_sha256,prior_registry_stream_sha256=prior['prior_jsonl_sha256'],bounded_grouping_sha256=a.groups_sha256,fallback_resolution_sha256=a.fallback_sha256,frontier_sha256=a.frontier_sha256,output_classes=rows,primary_id_rule='Every earlier primary ID is retained. A new bounded class is NQ11_ followed by the four16-digit big-endian hexadecimal canonical tensor words; its exact key and basis use the frozen1024-primal normalizer. Every unsupported class uses the exact original GQ11_ graph ID, with independently replayed physical basis evidence.',branch_disjointness='The complete invariant selection is computed before the1024 cap test, so supported/unsupported is GL invariant. The two exact canonical schemes cannot represent the same intrinsic tensor across branches.',alias_sources='All bounded aliases to earlier IDs are the exact prior normalization_tag mapping; all unsupported aliases are explicit in the pinned fallback stream. No finite-sector labels are introduced.')
 identity_path=a.output.parent/'identity.json';identity_body=(json.dumps(identity,indent=2)+'\n').encode();a.output.parent.mkdir(parents=True,exist_ok=True)
 if identity_path.exists():need(identity_path.read_bytes()==identity_body,'Conflicting immutable identity publication')
 else:
  with tempfile.NamedTemporaryFile(dir=a.output.parent,prefix='.identity-',delete=False)as f:it=pathlib.Path(f.name);f.write(identity_body)
  try:os.link(it,identity_path)
  finally:it.unlink(missing_ok=True)
 result=dict(schema='d2-alternating11-through30-sector-certification-v1',status='PASS',maximum_length=30,complete_within_stated_sector=True,intrinsic_dimension=11,output_condition='alternating',exact_distance=2,minimized_pareto_costs=['n','N','w'],output_equivalence='Intrinsic output tensor up to CNOT and S',files={a.frontier.name:a.frontier_sha256,'identity.json':sha(identity_path)},output_classes=rows,pareto_triples=rows,prior_classes_retained=44707,new_bounded_classes=new_bounded,new_original_graph_classes=new_fallback,physical_records=count,normalization_census=totals,inputs=inputs,evidence=evidence,publisher_admission=publisher_admission,source_sha256=sha(pathlib.Path(__file__).resolve()),width_proof='For a projective unit-check k11 witness, every inclusive cut has width at most12; the last cut attains12. Natural column order1..30 is reconstructible for every row.',scope_proof='Through29 is certified and every earlier alternating intrinsic11 primary ID/cost is retained. At length30 every alternating nonunit protocol and every unit protocol with physical k>11 strictly shortens to at most28 by the reviewed theorem. Thus only the complete projective unit k11 sector can add a Pareto point. Every nondegenerate such flag has exact distance2 and N=w12. Zero/degenerate flags remain counted and produce no new intrinsic11 output. Nonalternating outputs are a separate sector.')
 a.output.parent.mkdir(parents=True,exist_ok=True);temp=None
 try:
  with tempfile.NamedTemporaryFile(dir=a.output.parent,prefix='.'+a.output.name,delete=False)as f:temp=pathlib.Path(f.name);f.write((json.dumps(result,indent=2)+'\n').encode())
  os.link(temp,a.output)
 finally:
  if temp is not None:temp.unlink(missing_ok=True)
 print(json.dumps(dict(status='PASS',output_classes=rows,pareto_triples=rows,certificate_sha256=sha(a.output))))
if __name__=='__main__':main()
