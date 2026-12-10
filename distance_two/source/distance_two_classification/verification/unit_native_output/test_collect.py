"""Independent Python exact-set oracle for native tensor-key grouping."""
import hashlib,json,pathlib,struct,subprocess
import codec
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def encoded(key,index):return struct.pack('>4QQ',*key,index)
def main():
 out=H/'collect-validation';out.mkdir(exist_ok=False);worker=H/'collect';cases=[];total=0
 for source in sorted((H/'validation-final').glob('*.fixed')):
  rows=list(codec.read(source));expected={};unsupported=[]
  for r in rows:
   if r['status']==1:
    key=tuple(r['words']+[0]*(4-len(r['words'])));expected[key]=min(expected.get(key,r['index']),r['index'])
   if r['status']==2:unsupported.append(r['index'])
  b=out/(source.stem+'.keys');u=out/(source.stem+'.unsupported');r=subprocess.run([str(worker),'extract',str(source),str(b),str(u)],text=True,capture_output=True,check=True);summary=json.loads(r.stdout)
  assert b.read_bytes()==b''.join(encoded(k,i)for k,i in sorted(expected.items()))and u.read_bytes()==b''.join(i.to_bytes(8,'big')for i in unsupported)
  assert summary['count']==len(rows)and summary['bounded_unique']==len(expected)and summary['unsupported']==len(unsupported);total+=len(rows);cases.append(dict(source=source.name,source_sha256=sha(source),summary=summary))
 # Arbitrary overlap and deliberately different representatives exercise exact
 # whole-key ordering and minimum-index selection across every input source.
 raw=(out/'real30.keys').read_bytes();items=[struct.unpack('>4QQ',raw[j:j+40])for j in range(0,len(raw),40)];paths=[];expected={}
 for shard in range(7):
  subset=[]
  for j,row in enumerate(items):
   if(j+shard)%3:
    key=tuple(row[:4]);index=row[4]+10000*shard;subset.append(encoded(key,index));expected[key]=min(expected.get(key,index),index)
  p=out/f'merge-{shard}.keys';p.write_bytes(b''.join(subset));paths.append(p)
 target=out/'union.keys';r=subprocess.run([str(worker),'merge',str(target),*map(str,paths)],text=True,capture_output=True,check=True);assert target.read_bytes()==b''.join(encoded(k,i)for k,i in sorted(expected.items()))
 faults=[]
 for name,data in [('truncated',raw[:-1]),('reversed',raw[40:80]+raw[:40]),('duplicate',raw[:40]*2),('zero-key',bytes(32)+raw[32:40])]:
  p=out/(name+'.keys');p.write_bytes(data);r=subprocess.run([str(worker),'merge',str(out/(name+'.output')),str(p)],text=True,capture_output=True);assert r.returncode;faults.append(name)
 original=(H/'validation-final/real30.fixed').read_bytes()
 for name,change in [('wrong-ordinal',lambda b:b.__setitem__(64,1)),('high-padding',lambda b:b.__setitem__(64+44,128)),('wrong-status',lambda b:b.__setitem__(64+8,3)),('nonzero-reserved',lambda b:b.__setitem__(64+18,1))]:
  b=bytearray(original);change(b);p=out/(name+'.fixed');p.write_bytes(b);r=subprocess.run([str(worker),'extract',str(p),str(out/(name+'.bounded')),str(out/(name+'.unsupported'))],text=True,capture_output=True);assert r.returncode;faults.append(name)
 result=dict(schema='d2-native-output-key-collection-controls-v1',status='PASS',records=total,cases=cases,exact_python_union_classes=len(expected),hostile_cases_rejected=faults,source_sha256=sha(H/'collect.cpp'),test_source_sha256=sha(H/'test_collect.py'),codec_source_sha256=sha(H/'codec.py'),binary_sha256=sha(worker),scope='Exact extraction and unique full-key/minimum-ordinal union only. Input scientific validity and complete/cohort authority remain bound to the separately audited normalization receipts.')
 (out/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k]for k in('status','records','exact_python_union_classes','hostile_cases_rejected')}))
if __name__=='__main__':main()
