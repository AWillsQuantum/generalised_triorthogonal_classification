"""Refine both measured expensive boundary regions without changing scope."""
import argparse,hashlib,json,pathlib
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser()
 for name in('base','input','output'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 p.add_argument('--base-sha256',required=True)
 for side in('head','tail'):
  p.add_argument('--'+side+'-records',type=int,default=262144)
  p.add_argument('--'+side+'-chunk',type=int,default=1024)
 a=p.parse_args();assert not a.output.exists()and sha(a.base)==a.base_sha256
 base=json.loads(a.base.read_bytes());assert base['schema']=='d2-unit-native-normalization-plan-v1'and(base['n'],base['k'])==(30,11)
 assert a.head_records>=0 and a.tail_records>=0 and 1<=a.head_chunk<=base['chunk']<=65536 and 1<=a.tail_chunk<=base['chunk']
 assert a.input.stat().st_size==44*base['records'];head_end=min(base['records'],a.head_records);tail_start=max(0,base['records']-a.tail_records)
 ranges=[];end=0;entire=hashlib.sha256()
 with a.input.open('rb')as f:
  for r in base['ranges']:
   assert r['first']==end and 0<r['count']<=base['chunk'];body=f.read(44*r['count']);assert len(body)==44*r['count']and hashlib.sha256(body).hexdigest()==r['sha256'];entire.update(body)
   stop=end+r['count'];position=end
   while position<stop:
    boundary=min([stop]+[x for x in(head_end,tail_start)if position<x<stop])
    cap=base['chunk']
    if position<head_end:cap=min(cap,a.head_chunk)
    if position>=tail_start:cap=min(cap,a.tail_chunk)
    size=min(boundary-position,cap);assert size>0;piece=body[44*(position-end):44*(position-end+size)]
    ranges.append(dict(first=position,count=size,sha256=hashlib.sha256(piece).hexdigest()));position+=size
   end=stop
  assert end==base['records']and not f.read(1)and entire.hexdigest()==base['input_sha256']
 derived=dict(base,ranges=ranges,plan_source_sha256=sha(pathlib.Path(__file__).resolve()),range_refinement=dict(schema='d2-unit11-head-tail-refinement-v2',base_plan_sha256=a.base_sha256,base_source_sha256=base['plan_source_sha256'],head_records=a.head_records,head_chunk=a.head_chunk,tail_records=a.tail_records,tail_chunk=a.tail_chunk,last_head_record_exclusive=head_end,first_tail_record=tail_start))
 a.output.write_text(json.dumps(derived,sort_keys=True,separators=(',',':'))+'\n');print(json.dumps(dict(records=end,ranges=len(ranges),complete_physical_domain=base['complete_physical_domain'],plan_sha256=sha(a.output))))
if __name__=='__main__':main()
