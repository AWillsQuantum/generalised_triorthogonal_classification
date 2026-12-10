"""Replay a positive cohort's exported rows; never certify full-domain coverage."""
import argparse,bisect,gzip,hashlib,json,pathlib,struct,time
HERE=pathlib.Path(__file__).resolve().parent
def digest(path):
 with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(value,message):
 if not value:raise ValueError(message)
def main():
 p=argparse.ArgumentParser()
 for name in('groups','prior','fallback','frontier','report'):p.add_argument('--'+name,type=pathlib.Path,required=True);p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();start=time.monotonic();check(not a.output.exists(),'Immutable audit exists')
 pins={}
 for name in('groups','prior','fallback','frontier','report'):
  path=getattr(a,name);pin=getattr(a,name+'_sha256');check(digest(path)==pin,'Changed '+name);pins[name]=dict(path=str(path.resolve()),sha256=pin)
 group=json.loads(a.groups.read_bytes());prior=json.loads(a.prior.read_bytes());fallback=json.loads(a.fallback.read_bytes());report=json.loads(a.report.read_bytes())
 check(group['schema']=='d2-unit-native-multiplatform-output-groups-v1'and group['complete_for_normalization_domain']is True and group['complete_physical_domain']is False and(group['n'],group['k'])==(30,11),'Positive cohort required')
 check(fallback['schema']=='d2-unit11-exact-fallback-resolution-v1'and fallback['status']=='PASS'and fallback['complete_for_unsupported_domain']is True and fallback['groups_sha256']==a.groups_sha256 and fallback['physical_domain']==group['physical_ordinal_scope']and fallback['unsupported_physical']==group['unsupported'],'Wrong fallback authority')
 check(prior['schema']=='d2-alternating11-prior-retention-v1'and prior['status']=='PASS'and prior['classes']==44707 and prior['N']==prior['w']==12,'Wrong prior registry')
 bounded=a.groups.parent/group['bounded_records']['path'];old=a.prior.parent/'prior.jsonl';resolved=a.fallback.parent/fallback['records']['file']
 for path,pin in((bounded,group['bounded_records']['sha256']),(old,prior['prior_jsonl_sha256']),(resolved,fallback['records']['sha256'])):check(digest(path)==pin,'Changed source stream')
 check(bounded.stat().st_size==40*group['bounded_classes'],'Wrong key-stream length')
 ends=[];identities=[];receiptpins=[];count=0
 for i,claim in enumerate(group['range_receipts']):
  file=a.groups.parent/f'leaf-{i:06d}'/'receipt.json';check(digest(file)==claim['extraction_receipt_sha256']and claim['range_id']==i,'Changed extraction receipt');r=json.loads(file.read_bytes());s=r['independent'];check(r['inputs']['authority']==group['authority']and s['first']==count and(s['n'],s['k'])==(30,11)and s['count']>0,'Invalid source range');count+=s['count'];ends.append(count);identities.append(claim['normalization_identity_sha256']);receiptpins.append(claim['normalization_receipt_sha256']);check(r['inputs']['normalization_receipt_sha256']==receiptpins[-1]and identities[-1]in group['authority']['normalization_identities_sha256'],'Changed representative platform')
 check(count==group['records'],'Incomplete selected normalization domain')
 rows=known_bounded=new_bounded=known_fallback=new_fallback=0;oldids=set();oldtags=set()
 constants=dict(r=1,k=11,intrinsic_k=11,d_Z=2,N=12,w=12)
 with gzip.open(a.frontier,'rt')as stream:
  def compare(expected):
   nonlocal rows
   check(all(key not in expected or expected[key]==value for key,value in constants.items()),'Source contradicts fixed sector parameters');line=stream.readline();check(bool(line),'Truncated exported stream');actual=json.loads(line);check(actual==dict(expected,**constants),'Exported row differs from exact source and witness');rows+=1
  with old.open()as f:
   for line in f:
    obj=json.loads(line);check(obj['output_id']not in oldids and obj['normalization_tag']not in oldtags and obj['n']<=29 and obj['N']==obj['w']==12,'Conflicting prior class');oldids.add(obj['output_id']);oldtags.add(obj['normalization_tag']);compare(obj)
  check(len(oldids)==44707,'Missing prior classes');previous=None
  with bounded.open('rb',buffering=1<<20)as f:
   while record:=f.read(40):
    key=record[:32];check(len(record)==40 and(previous is None or previous<key),'Bad full key ordering');previous=key;words=struct.unpack('>4Q',key);ordinal=int.from_bytes(record[32:],'big');check(any(words)and words[3]<(1<<39)and ordinal<count,'Invalid tensor or source ordinal')
    if 'bounded-'+key.hex()in oldtags:known_bounded+=1;continue
    label='NQ11_'+key.hex();check(label not in oldids,'Unmapped original ID collision');rid=bisect.bisect_right(ends,ordinal);check(rid<len(ends),'Out-of-domain representative')
    witness=dict(kind='normalized-unit-physical-record',physical_index=ordinal,physical_input_sha256=group['physical_ordinal_scope']['input_sha256'],physical_proof_sha256=group['physical_ordinal_scope']['producer_proof_sha256'],normalization_campaigns_sha256=group['authority']['normalization_campaigns_sha256'],grouping_sha256=a.groups_sha256,normalization_identity_sha256=identities[rid],normalization_range_id=rid,normalization_receipt_sha256=receiptpins[rid],normalization_plan_sha256=group['authority']['plan_sha256'],column_order='1..30',width_proof='Unit check: every inclusive cut has width at most k+1 and the last cut attains k+1.')
    compare(dict(output_id=label,n=30,output_words=list(words),canonicalization='intrinsic-spanning-graph-1024-v1',witness=witness));new_bounded+=1
  seen=set()
  with resolved.open()as f:
   for line in f:
    obj=json.loads(line);label=obj['output_id'];check(label.startswith('GQ11_')and label not in seen,'Bad fallback namespace/duplicate');seen.add(label)
    if label in oldids:known_fallback+=1;continue
    check(not(set(obj.get('aliases',[]))&oldids)and obj['n']==30 and obj['N']==obj['w']==12,'Wrong fallback identity/cost');compare(obj);new_fallback+=1
  check(not stream.readline(),'Extra exported records')
 check(new_bounded+known_bounded==group['bounded_classes']and len(seen)==fallback['records']['classes']and rows==44707+new_bounded+new_fallback,'Class counts differ')
 check(report['schema']=='d2-alternating11-multiplatform-frontier-stream-export-v2'and report['complete_physical_domain']is False and report['complete_for_unsupported_domain']is True and report['not_a_standalone_sector_certificate']is True and(report['maximum_length'],report['intrinsic_dimension'],report['output_condition'],report['exact_distance'])==(30,11,'alternating',2)and report['output_classes']==report['pareto_triples']==rows and report['prior_classes_retained']==44707 and report['files'][a.frontier.name]==a.frontier_sha256,'Wrong report scope/count/hash')
 check(report['exporter_sha256']==digest(HERE/'export_multiplatform_frontier_v2.py')and len(report['sources'])==3 and set(report['sources'].values())=={a.groups_sha256,a.prior_sha256,a.fallback_sha256},'Changed exporter/input closure')
 for name,value in(('new_bounded_classes',new_bounded),('known_bounded_classes',known_bounded),('new_fallback_classes',new_fallback),('known_fallback_classes',known_fallback)):check(report[name]==value,'Wrong report tally')
 result=dict(schema='d2-unit11-positive-export-independent-stream-replay-v1',status='PASS',complete_physical_domain=False,complete_sector_certification=False,scope='Every exported positive row, exact class ID, prior cost and representative witness binding is replayed against the previously independently checked cohort grouping and fallback. No exhaustive length30 classification is claimed.',records=rows,prior_classes_retained=44707,new_bounded_classes=new_bounded,new_fallback_classes=new_fallback,known_bounded_classes=known_bounded,known_fallback_classes=known_fallback,inputs=pins,source_sha256=digest(pathlib.Path(__file__)),seconds=time.monotonic()-start)
 a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
