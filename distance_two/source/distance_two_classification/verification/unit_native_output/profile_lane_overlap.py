"""Exact bounded-output overlap of completed cohort lanes; no completeness inference."""
import argparse,hashlib,json,pathlib,subprocess,time
import collect_audit
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
 worker=H/'collect-build/collect';build=json.loads(worker.with_suffix('.build.json').read_bytes());assert sha(worker)==build['binary_sha256'];assert build['inputs']['sources']=={n:sha(H/n)for n in('collect.cpp','build_collect.py')}
 started=time.monotonic();lanes={};streams={};calls=[]
 def call(command):
  r=subprocess.run(list(map(str,command)),capture_output=True,text=True,timeout=120);assert r.returncode==0,r.stderr;result=json.loads(r.stdout);calls.append(result);return result
 for name in ('E2','E4','E6'):
  source=D/'results/unit30-q11-cohort-a985d61b18e4e02b'/name/'normalization';lane=int(name[1:]);report=source/f'shard-{lane:04d}-of-0008.json';r=json.loads(report.read_bytes());assert r['range_ids']==list(range(lane,610,8));out=a.output/name;out.mkdir();parts=[];records=unsupported=degenerate=0
  for entry in r['receipts']:
   i=entry['range_id'];receipt=source/'chunks'/f'{i:09}.json';data=receipt.with_suffix('.bin');assert sha(receipt)==entry['sha256'];v=json.loads(receipt.read_bytes());assert sha(data)==v['data_sha256'];bounded=out/f'{i:09}.bin';extra=out/f'{i:09}.unsupported';native=call([worker,'extract',data,bounded,extra]);audit=collect_audit.extract(data,bounded,extra,lambda:None);assert all(native[k]==x for k,x in audit.items());parts.append(bounded);records+=v['summary']['count'];unsupported+=v['summary']['unsupported'];degenerate+=v['summary']['intrinsic_less_than_physical']
  final=out/'union.bin';native=call([worker,'merge',final,*parts]);audit=collect_audit.union(final,parts,lambda:None);assert all(native[k]==x for k,x in audit.items());streams[name]=final;lanes[name]=dict(physical_records=records,bounded_unique=audit['unique'],unsupported=unsupported,degenerate=degenerate,completion_sha256=sha(report),bounded_sha256=sha(final))
 unions={}
 for names in (('E2','E4'),('E2','E6'),('E4','E6'),('E2','E4','E6')):
  output=a.output/('-'.join(names)+'.bin');paths=[streams[x]for x in names];native=call([worker,'merge',output,*paths]);audit=collect_audit.union(output,paths,lambda:None);assert all(native[k]==x for k,x in audit.items());unions['+'.join(names)]=dict(unique=audit['unique'],sha256=sha(output))
 pairs={'+'.join(names):lanes[names[0]]['bounded_unique']+lanes[names[1]]['bounded_unique']-unions['+'.join(names)]['unique']for names in(('E2','E4'),('E2','E6'),('E4','E6'))}
 triple=unions['E2+E4+E6']['unique']-sum(x['bounded_unique']for x in lanes.values())+sum(pairs.values());assert 0<=triple<=min(pairs.values())
 result=dict(schema='d2-unit11-real-completed-lane-exact-overlap-v1',status='PASS',scope='Exact full-key equality among three completed disjoint official cohort lanes. This is neither a full physical domain nor an extrapolated output completeness claim.',lanes=lanes,unions=unions,pair_intersections=pairs,triple_intersection=triple,physical_records=sum(x['physical_records']for x in lanes.values()),seconds=time.monotonic()-started,sources={n:sha(H/n)for n in('profile_lane_overlap.py','collect.cpp','collect_audit.py','build_collect.py')},collector_build_sha256=sha(worker.with_suffix('.build.json')))
 (a.output/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
