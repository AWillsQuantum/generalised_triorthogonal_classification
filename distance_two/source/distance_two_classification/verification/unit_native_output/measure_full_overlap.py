"""Exact key overlap in a bounded official subset; no completeness extrapolation."""
import hashlib,json,pathlib,struct,time
H=pathlib.Path(__file__).resolve().parent;D2=H.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 begun=time.monotonic();prefix='unit11-full-19deb712f65600ed-07a8e90c4843-';lanes={};sets={};evidence=[]
 for site,tag in(('engaging','E00'),('engaging','E01'),('engaging','E02'),('laptop','M15')):
  root=D2/'results'/site/(prefix+tag);plan=json.loads((root/'plan.json').read_bytes());identity=root/'normalization/identity.json';ip=sha(identity);paths=sorted((root/'normalization/chunks').glob('*.json'))[:64];assert len(paths)==64;keys=set();bounded=physical=0
  for path in paths:
   receipt=json.loads(path.read_bytes());r=receipt['inputs']['range'];index=receipt['inputs']['range_id'];assert receipt['inputs']==dict(identity_sha256=ip,range_id=index,range=plan['ranges'][index]);binary=path.with_suffix('.bin');data=binary.read_bytes();assert hashlib.sha256(data).hexdigest()==receipt['data_sha256'];magic,n,k,first,count,version,size,pad=struct.unpack('>8sIIQQII24s',data[:64]);assert(magic,n,k,first,count,version,size,pad)==(b'D2UNO11\0',30,11,r['first'],r['count'],1,80,b'\0'*24)and len(data)==64+80*count;selected=0
   for i in range(count):
    offset=64+80*i;assert struct.unpack_from('>Q',data,offset)[0]==first+i
    if data[offset+8]==1:keys.add(data[offset+20:offset+52]);selected+=1
   assert selected==receipt['independent_replay']['bounded'];physical+=count;bounded+=selected;evidence.append(dict(file=str(path.relative_to(D2)),sha256=sha(path),data_sha256=receipt['data_sha256']))
  sets[tag]=keys;lanes[tag]=dict(ranges=len(paths),physical_records=physical,bounded_occurrences=bounded,bounded_distinct_keys=len(keys))
 union=set();incremental={}
 for tag,keys in sets.items():before=len(union);union.update(keys);incremental[tag]=len(union)-before
 pairs={a+':'+b:len(sets[a]&sets[b])for i,a in enumerate(sets)for b in list(sets)[i+1:]};out=H/'full-overlap-first64-v1.json';assert not out.exists();v=dict(schema='d2-unit11-exact-subset-overlap-measurement-v1',source_sha256=sha(pathlib.Path(__file__)),status='PASS',complete_physical_domain=False,selected_ranges_only=True,lanes=lanes,pair_intersections=pairs,incremental_distinct=incremental,union_distinct=len(union),total_bounded_occurrences=sum(x['bounded_occurrences']for x in lanes.values()),evidence=evidence,seconds=time.monotonic()-begun,scope='Exact full32-byte bounded keys only in the first64 completed intervals from four disjoint lanes. This measures overlap; no class-count, absence or runtime guarantee for the complete corpus follows.');out.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps({k:v[k]for k in('lanes','pair_intersections','union_distinct','total_bounded_occurrences','seconds')}))
if __name__=='__main__':main()
