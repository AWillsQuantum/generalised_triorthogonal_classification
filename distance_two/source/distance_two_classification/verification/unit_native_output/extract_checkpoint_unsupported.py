"""Positive unsupported witnesses from explicitly listed committed checkpoints.

This is a discovery aid for the exact fallback resolver. It never claims
complete normalization, class coverage, or a complete unsupported census.
"""
import argparse,hashlib,json,pathlib,struct
import codec
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser()
 for name in('campaign','plan','input','output'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 p.add_argument('--identity-sha256',required=True);p.add_argument('--plan-sha256',required=True)
 a=p.parse_args();assert not a.output.exists()
 assert sha(a.plan)==a.plan_sha256 and sha(a.campaign/'identity.json')==a.identity_sha256
 plan=json.loads(a.plan.read_bytes());identity=json.loads((a.campaign/'identity.json').read_bytes())
 assert plan['n']==30 and plan['k']==11 and identity['plan_sha256']==a.plan_sha256 and identity['input_sha256']==plan['input_sha256']==sha(a.input)
 records=[];pins=[];physical_count=0
 with a.input.open('rb')as physical:
  for rp in sorted((a.campaign/'chunks').glob('*.json')):
   r=json.loads(rp.read_bytes());rid=r['inputs']['range_id'];domain=plan['ranges'][rid];bp=rp.with_suffix('.bin')
   assert r['schema']=='d2-unit-native-normalization-range-v1'and r['inputs']==dict(identity_sha256=a.identity_sha256,range_id=rid,range=domain)and r['data_sha256']==sha(bp)and r['independent_replay']['status']=='PASS'
   unsupported=0
   for row in codec.read(bp,(30,11,domain['first'],domain['count'])):
    if row['status']!=2:continue
    physical.seek(row['index']*44);logical=list(struct.unpack('>11I',physical.read(44)));codec.replay(30,11,logical,row)
    records.append(dict(physical_index=row['index'],logical_rows=logical,check_rows=[(1<<30)-1],words=codec.words(logical),selection=row,range_id=rid,normalization_receipt_sha256=sha(rp)))
    unsupported+=1
   assert unsupported==r['independent_replay']['unsupported'];physical_count+=domain['count'];pins.append(dict(range_id=rid,receipt_sha256=sha(rp),data_sha256=r['data_sha256'],records=domain['count'],unsupported=unsupported))
 result=dict(schema='d2-unit11-physically-anchored-unsupported-checkpoints-v1',complete=False,physical_input_sha256=plan['input_sha256'],physical_proof_sha256=plan['producer_proof_sha256'],plan_sha256=a.plan_sha256,normalization_identity_sha256=a.identity_sha256,observed_committed_records=physical_count,observed_ranges=pins,records=records,sources={n:sha(H/n)for n in('extract_checkpoint_unsupported.py','codec.py')},scope='Only the listed committed source-bound checkpoint intervals. Every emitted physical row and intrinsic tensor is independently replayed. This is positive discovery evidence, never a complete unsupported set or output equivalence certificate.')
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps(dict(status='PASS',committed_records=physical_count,unsupported=len(records),output_sha256=sha(a.output))))
if __name__=='__main__':main()
