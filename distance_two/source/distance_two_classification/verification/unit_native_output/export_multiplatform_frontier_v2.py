"""Streaming q11 sector exporter with immutable prior IDs and compact witnesses.

The gzip JSONL is a presentation of separately audited grouping and fallback
proofs. This tool never upgrades a selected cohort to a complete physical
domain; a final sector certificate is a separate reviewed publication.
"""
import argparse,bisect,gzip,hashlib,json,os,pathlib,struct,tempfile
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,s):
 if not ok:raise ValueError(s)
def main():
 p=argparse.ArgumentParser()
 for name in('groups','prior','fallback','output'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 for name in('groups','prior','fallback'):p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--allow-incomplete-cohort',action='store_true');a=p.parse_args();need(not a.output.exists()and not a.output.with_suffix(a.output.suffix+'.report.json').exists(),'Fresh export required')
 for path,pin in((a.groups,a.groups_sha256),(a.prior,a.prior_sha256),(a.fallback,a.fallback_sha256)):need(sha(path)==pin,'Caller-pinned sector evidence changed')
 groups=json.loads(a.groups.read_bytes());prior=json.loads(a.prior.read_bytes());fallback=json.loads(a.fallback.read_bytes())
 need(groups['schema']=='d2-unit-native-multiplatform-output-groups-v1'and groups['complete_for_normalization_domain']and(groups['n'],groups['k'])==(30,11),'Wrong q11 grouping scope')
 need(groups['complete_physical_domain']or a.allow_incomplete_cohort,'Incomplete cohort requires explicit opt-in')
 need(prior['schema']=='d2-alternating11-prior-retention-v1'and prior['status']=='PASS'and prior['classes']==44707 and prior['N']==prior['w']==12,'Incomplete prior registry')
 need(fallback['schema']=='d2-unit11-exact-fallback-resolution-v1'and fallback['groups_sha256']==a.groups_sha256 and fallback['physical_domain']==groups['physical_ordinal_scope']and fallback['unsupported_physical']==groups['unsupported'],'Wrong unresolved-output domain')
 need(fallback['complete_for_unsupported_domain']or a.allow_incomplete_cohort,'Unresolved outputs cannot enter a complete sector')
 pp=a.prior.parent/'prior.jsonl';bp=a.groups.parent/groups['bounded_records']['path'];fp=a.fallback.parent/fallback['records']['file']
 need(sha(pp)==prior['prior_jsonl_sha256']and sha(bp)==groups['bounded_records']['sha256']and sha(fp)==fallback['records']['sha256'],'Published source stream changed')
 need(bp.stat().st_size==40*groups['bounded_classes'],'Wrong full-key stream length')
 range_starts=[];range_stops=[];range_identities=[];range_receipts=[];end=0
 for i,claim in enumerate(groups['range_receipts']):
  leaf=a.groups.parent/f'leaf-{i:06d}'/'receipt.json';need(claim['range_id']==i and sha(leaf)==claim['extraction_receipt_sha256'],'Changed source-bound extraction range');r=json.loads(leaf.read_bytes());stats=r['independent'];need(r['inputs']['authority']==groups['authority']and stats['first']==end and(stats['n'],stats['k'])==(30,11)and stats['count']>0,'Wrong extraction range scope');identity=claim['normalization_identity_sha256'];need(identity in groups['authority']['normalization_identities_sha256']and r['inputs']['normalization_receipt_sha256']==claim['normalization_receipt_sha256'],'Changed native range identity');range_starts.append(end);end+=stats['count'];range_stops.append(end);range_identities.append(identity);range_receipts.append(claim['normalization_receipt_sha256'])
 need(end==groups['records'],'Incomplete physical ordinal range map')

 prior_ids=set();prior_tags={};prior_rows=[]
 with pp.open()as f:
  for line in f:
   row=json.loads(line);label=row['output_id'];need(label not in prior_ids and row['N']==row['w']==12 and row['n']<=29,'Conflicting prior ID/cost');prior_ids.add(label);prior_tags[row['normalization_tag']]=label;prior_rows.append(row)
 need(len(prior_rows)==44707 and len(prior_tags)==44707,'Incomplete/inconsistent prior stream')
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=None;count=new_bounded=known_bounded=new_fallback=known_fallback=0
 try:
  with tempfile.NamedTemporaryFile(prefix='.'+a.output.name,dir=a.output.parent,delete=False)as raw:
   temporary=pathlib.Path(raw.name)
   with gzip.GzipFile(fileobj=raw,mode='wb',filename='',mtime=0,compresslevel=6)as out:
    def emit(row):
     nonlocal count
     row=dict(row,r=1,k=11,intrinsic_k=11,d_Z=2,N=12,w=12);out.write((json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode());count+=1
    for row in prior_rows:emit(row)
    previous=None
    with bp.open('rb',buffering=1<<20)as f:
     while data:=f.read(40):
      need(len(data)==40 and(previous is None or previous<data[:32]),'Full tensor keys not strictly increasing');previous=data[:32];words=struct.unpack('>4Q',data[:32]);index=int.from_bytes(data[32:],'big');need(any(words)and words[3]<(1<<39)and index<groups['records'],'Invalid bounded tensor/index')
      tag='bounded-'+data[:32].hex()
      if tag in prior_tags:known_bounded+=1;continue
      label='NQ11_'+data[:32].hex();need(label not in prior_ids,'Unmapped prior primary ID collision')
      rid=bisect.bisect_right(range_starts,index)-1;need(0<=rid<len(range_starts)and index<range_stops[rid],'Class witness outside normalization ranges')
      emit(dict(output_id=label,n=30,output_words=list(words),canonicalization='intrinsic-spanning-graph-1024-v1',witness=dict(kind='normalized-unit-physical-record',physical_index=index,physical_input_sha256=groups['physical_ordinal_scope']['input_sha256'],physical_proof_sha256=groups['physical_ordinal_scope']['producer_proof_sha256'],normalization_campaigns_sha256=groups['authority']['normalization_campaigns_sha256'],grouping_sha256=a.groups_sha256,normalization_identity_sha256=range_identities[rid],normalization_range_id=rid,normalization_receipt_sha256=range_receipts[rid],normalization_plan_sha256=groups['authority']['plan_sha256'],column_order='1..30',width_proof='Unit check: every inclusive cut has width at most k+1 and the last cut attains k+1.')));new_bounded+=1
    fallback_ids=set();fallback_count=0
    with fp.open()as f:
     for line in f:
      row=json.loads(line);label=row['output_id'];need(label not in fallback_ids and not label.startswith('NQ11_'),'Fallback labels must have a separate exact scheme and unique primary IDs');fallback_ids.add(label);fallback_count+=1
      if label in prior_ids:known_fallback+=1;continue
      need(not(set(row.get('aliases',[]))&prior_ids),'Prior alias must retain its original primary ID');need(row['n']==30 and row['N']==row['w']==12,'Wrong new fallback costs');emit(row);new_fallback+=1
    need(fallback_count==fallback['records']['classes'],'Fallback stream count differs')
  need(count==44707+new_bounded+new_fallback and new_bounded+known_bounded==groups['bounded_classes'],'Exported class counts differ')
  os.link(temporary,a.output);temporary.unlink();temporary=None
 finally:
  if temporary is not None:temporary.unlink(missing_ok=True)
 report=dict(schema='d2-alternating11-multiplatform-frontier-stream-export-v2',complete_physical_domain=groups['complete_physical_domain'],complete_for_unsupported_domain=fallback['complete_for_unsupported_domain'],not_a_standalone_sector_certificate=True,maximum_length=30,intrinsic_dimension=11,output_condition='alternating',exact_distance=2,output_classes=count,pareto_triples=count,prior_classes_retained=44707,new_bounded_classes=new_bounded,known_bounded_classes=known_bounded,new_fallback_classes=new_fallback,known_fallback_classes=known_fallback,files={a.output.name:sha(a.output)},sources={str(path):pin for path,pin in((a.groups,a.groups_sha256),(a.prior,a.prior_sha256),(a.fallback,a.fallback_sha256))},exporter_sha256=sha(pathlib.Path(__file__).resolve()),scope='Every prior alternating q11 primary ID and exact earlier cost is retained. New records have n30,N=w12 and reconstructible literal unit-check witnesses. Complete sector admission still requires the separately reviewed global ancestry, identity, degenerate-dominance and width certificate.')
 a.output.with_suffix(a.output.suffix+'.report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
