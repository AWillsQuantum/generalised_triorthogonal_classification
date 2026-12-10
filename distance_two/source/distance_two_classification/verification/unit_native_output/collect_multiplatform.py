"""Exact grouping of disjoint source-bound platform normalization intervals.

Every local extraction and every merge is independently replayed, including
cached nodes on resume. The output retains the physical corpus identity, so a
cohort ordinal can never silently become a full-corpus ordinal.
"""
import argparse,fcntl,hashlib,json,os,pathlib,shutil,signal,subprocess,tempfile,time
import collect_audit
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def need(b,s):
 if not b:raise ValueError(s)
def main():
 p=argparse.ArgumentParser()
 for x in('plan','campaigns','worker','output'):p.add_argument('--'+x,type=pathlib.Path,required=True)
 for x in('plan','campaigns','build'):p.add_argument('--'+x+'-sha256',required=True)
 p.add_argument('--seconds',type=float,default=3300);p.add_argument('--fan-in',type=int,default=64);a=p.parse_args();begun=time.monotonic();deadline=begun+a.seconds
 need(a.seconds>0 and 2<=a.fan_in<=128,'Finite budget and bounded merge fan-in required')
 def budget():need(time.monotonic()<deadline,'Finite collection deadline')
 def interrupt(*_):raise InterruptedError('Collection interrupted')
 for sig in(signal.SIGINT,signal.SIGTERM):signal.signal(sig,interrupt)
 def run(cmd):
  budget();proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   out,err=proc.communicate(timeout=max(.01,deadline-time.monotonic()));need(proc.returncode==0,'Collector failed: '+err.decode(errors='replace')[-2000:]);budget();return json.loads(out)
  finally:
   try:os.killpg(proc.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   proc.wait()
 need(sha(a.plan)==a.plan_sha256 and sha(a.campaigns)==a.campaigns_sha256,'Caller-pinned normalization authority changed')
 plan=json.loads(a.plan.read_bytes());need(plan['schema']=='d2-unit-native-normalization-plan-v1','Wrong normalization plan schema')
 br=a.worker.with_suffix('.build.json');need(sha(br)==a.build_sha256,'Collector build pin differs');build=json.loads(br.read_bytes());need(build['schema']=='d2-native-output-collector-build-v1'and build['binary_sha256']==sha(a.worker)and build['inputs']['sources']=={n:sha(H/n)for n in('collect.cpp','build_collect.py')},'Collector source/binary changed')
 need(8<=plan['n']<=30 and 1<=plan['k']<=11 and plan['chunk']<=65536,'Unsupported plan');end=0
 for r in plan['ranges']:need(r['first']==end and 0<r['count']<=plan['chunk'],'Noncontiguous plan');end+=r['count']
 need(end==plan['records'],'Incomplete plan coverage');a.output.mkdir(parents=True,exist_ok=True);lock=(a.output/'lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 campaigns=json.loads(a.campaigns.read_bytes());need(campaigns['schema']=='d2-unit-native-disjoint-platform-campaigns-v1'and campaigns['plan_sha256']==a.plan_sha256 and 1<=len(campaigns['campaigns'])<=64,'Wrong platform campaign authority');allowed={};identities=set();source_closure={n:sha(H/n)for n in('run.py','resource_exec.py','process_control.py','worker.cpp','normalize_pinned.cpp','build.py','audit.cpp','build_audit.py')}
 for entry in campaigns['campaigns']:
  campaign=a.campaigns.parent/entry['directory'];identity_sha=entry['identity_sha256'];need(identity_sha not in identities and sha(campaign/'identity.json')==identity_sha,'Repeated or changed platform identity');identities.add(identity_sha);identity=json.loads((campaign/'identity.json').read_bytes())
  need(identity['schema']=='d2-unit-native-normalization-execution-v1'and identity['plan_sha256']==a.plan_sha256 and identity['input_sha256']==plan['input_sha256']and identity['sources']==source_closure,'Different platform scientific source or physical scope')
  need(entry['reports'],'Missing completed platform report')
  for report_entry in entry['reports']:
   path=campaign/report_entry['file'];need(sha(path)==report_entry['sha256'],'Completed platform report changed');report=json.loads(path.read_bytes());need(report['schema']=='d2-unit-native-normalization-shard-v1'and report['identity_sha256']==identity_sha and report['complete_assigned_ranges']and 1<=report['shards']<=4096 and 0<=report['shard']<report['shards'],'Incomplete/unknown shard authority')
   expected=list(range(report['shard'],len(plan['ranges']),report['shards']));need(report['range_ids']==expected and[r['range_id']for r in report['receipts']]==expected,'Wrong platform shard domain')
   for claim in report['receipts']:need(claim['range_id']not in allowed,'Overlapping platform authority');allowed[claim['range_id']]=(claim['sha256'],campaign,identity_sha)
 need(sorted(allowed)==list(range(len(plan['ranges']))),'Incomplete normalization range authority')
 sources={n:sha(H/n)for n in('collect_multiplatform.py','collect_audit.py','collect.cpp','build_collect.py')};authority=dict(plan_sha256=a.plan_sha256,normalization_campaigns_sha256=a.campaigns_sha256,normalization_identities_sha256=sorted(identities),collector_build_sha256=a.build_sha256,sources=sources)
 leaves=[];total_bounded=total_unsupported=zero=radical=0;hist={};receipt_pins=[]
 for i,r in enumerate(plan['ranges']):
  budget();receipt_pin,campaign,identity_sha=allowed[i];rp=campaign/'chunks'/f'{i:09}.json';bp=rp.with_suffix('.bin');need(sha(rp)==receipt_pin,'Audited normalization receipt differs from pinned completion');receipt=json.loads(rp.read_bytes());need(receipt['schema']=='d2-unit-native-normalization-range-v1'and receipt['inputs']==dict(identity_sha256=identity_sha,range_id=i,range=r)and receipt['data_sha256']==sha(bp),'Missing or changed audited normalization interval')
  replay=receipt['independent_replay'];need(replay['status']=='PASS'and(replay['n'],replay['k'],replay['first'],replay['count'])==(plan['n'],plan['k'],r['first'],r['count']),'Wrong independent interval replay')
  target=a.output/f'leaf-{i:06}';claim=dict(authority=authority,range_id=i,normalization_receipt_sha256=sha(rp),normalization_data_sha256=receipt['data_sha256'])
  created=not target.exists()
  if created:
   temp=pathlib.Path(tempfile.mkdtemp(prefix='.leaf-',dir=a.output))
   try:
    summary=run([str(a.worker),'extract',str(bp),str(temp/'bounded.bin'),str(temp/'unsupported.bin')]);checked=collect_audit.extract(bp,temp/'bounded.bin',temp/'unsupported.bin',budget);need(all(summary[k]==v for k,v in checked.items()),'Independent extraction differs');value=dict(schema='d2-native-output-key-leaf-v1',inputs=claim,summary=summary,independent=checked,bounded_sha256=sha(temp/'bounded.bin'),unsupported_sha256=sha(temp/'unsupported.bin'));budget();(temp/'receipt.json').write_bytes(packed(value));temp.replace(target)
   finally:
    if temp.exists():shutil.rmtree(temp)
  value=json.loads((target/'receipt.json').read_bytes());need(value['inputs']==claim and value['bounded_sha256']==sha(target/'bounded.bin')and value['unsupported_sha256']==sha(target/'unsupported.bin'),'Cached extraction changed')
  if not created:checked=collect_audit.extract(bp,target/'bounded.bin',target/'unsupported.bin',budget)
  need(value['independent']==checked,'Cached extraction differs from original normalized bytes')
  need(checked['bounded_occurrences']==replay['bounded']and checked['unsupported']==replay['unsupported']and checked['intrinsic_counts']==replay['intrinsic_counts'],'Interval status/rank census differs')
  total_bounded+=replay['bounded'];total_unsupported+=replay['unsupported'];zero+=replay['zero'];radical+=replay['intrinsic_less_than_physical']
  for q,v in replay['intrinsic_counts'].items():hist[q]=hist.get(q,0)+v
  receipt_pins.append(dict(range_id=i,normalization_identity_sha256=identity_sha,normalization_receipt_sha256=sha(rp),extraction_receipt_sha256=sha(target/'receipt.json')));leaves.append(target/'bounded.bin')
 need(total_bounded+total_unsupported+zero+radical==plan['records'],'Global normalization census mismatch');level=0;current=leaves
 if not current:
  empty=a.output/'empty.bin'
  if not empty.exists():empty.write_bytes(b'')
  need(empty.stat().st_size==0,'Empty corpus data differs');current=[empty]
 while len(current)>1:
  later=[]
  for offset in range(0,len(current),a.fan_in):
   budget();inputs=current[offset:offset+a.fan_in];target=a.output/f'merge-{level:02}-{offset//a.fan_in:06}';claim=dict(authority=authority,source_sha256=[sha(p)for p in inputs])
   created=not target.exists()
   if created:
    temp=pathlib.Path(tempfile.mkdtemp(prefix='.merge-',dir=a.output))
    try:
     summary=run([str(a.worker),'merge',str(temp/'bounded.bin'),*map(str,inputs)]);checked=collect_audit.union(temp/'bounded.bin',inputs,budget);need(all(summary[k]==v for k,v in checked.items()),'Independent key union differs');value=dict(schema='d2-native-output-key-union-proof-v1',inputs=claim,summary=summary,independent=checked,bounded_sha256=sha(temp/'bounded.bin'));budget();(temp/'receipt.json').write_bytes(packed(value));temp.replace(target)
    finally:
     if temp.exists():shutil.rmtree(temp)
   value=json.loads((target/'receipt.json').read_bytes());need(value['inputs']==claim and value['bounded_sha256']==sha(target/'bounded.bin'),'Cached key union changed')
   if not created:checked=collect_audit.union(target/'bounded.bin',inputs,budget)
   need(value['independent']==checked,'Cached union differs from original children');later.append(target/'bounded.bin')
  current=later;level+=1
 final=current[0];need(final.stat().st_size%40==0,'Truncated final key stream');need(sha(a.plan)==a.plan_sha256 and sha(a.campaigns)==a.campaigns_sha256,'Final authority changed');need(all(sha(a.campaigns.parent/entry['directory']/'identity.json')==entry['identity_sha256']and all(sha(a.campaigns.parent/entry['directory']/r['file'])==r['sha256']for r in entry['reports'])for entry in campaigns['campaigns']),'Final platform identity/report changed');budget()
 result=dict(schema='d2-unit-native-multiplatform-output-groups-v1',complete_for_normalization_domain=True,complete_physical_domain=plan['complete_physical_domain'],complete_output_classification=False,n=plan['n'],k=plan['k'],records=plan['records'],bounded_occurrences=total_bounded,bounded_classes=final.stat().st_size//40,unsupported=total_unsupported,zero=zero,degenerate_nonzero=radical,intrinsic_counts=hist,authority=authority,range_receipts=receipt_pins,bounded_records=dict(path=str(final.relative_to(a.output)),sha256=sha(final),bytes_per_record=40,encoding='four big-endian uint64 canonical tensor words followed by least physical ordinal uint64'),unsupported_encoding='Each leaf unsupported.bin is an ordered uint64 physical ordinal stream; no unsupported class is merged or discarded.',physical_ordinal_scope=dict(input_sha256=plan['input_sha256'],producer_proof_sha256=plan['producer_proof_sha256']),scope=plan['scope']+' Exact bounded output-key grouping only; unresolved outputs, prior aliases and final Pareto scope require separate certificates.')
 dest=a.output/'groups.json'
 if dest.exists():need(dest.read_bytes()==packed(result),'Conflicting immutable group receipt')
 else:
  temp=a.output/'.groups.writing';temp.write_bytes(packed(result));temp.replace(dest)
 print(json.dumps(dict(status='PASS',records=plan['records'],bounded_classes=result['bounded_classes'],unsupported=total_unsupported,seconds=time.monotonic()-begun)))
if __name__=='__main__':main()
