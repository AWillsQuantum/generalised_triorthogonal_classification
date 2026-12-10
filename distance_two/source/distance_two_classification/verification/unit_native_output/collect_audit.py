"""Independent exact grouping checks; no production collector imports.

Scientific physical/basis validity belongs to the externally pinned frozen
normalization audit. This layer proves extraction and the complete full-key
union, including the chosen least physical ordinal, by literal byte equality.
"""
import heapq,pathlib,struct
HEADER=struct.Struct('>8sIIQQII24s')
def extract(normalized,bounded,unsupported,check=lambda:None):
 body=pathlib.Path(normalized).read_bytes();magic,n,k,first,count,version,size,pad=HEADER.unpack(body[:64])
 if magic!=b'D2UNO11\0'or version!=1 or size!=80 or any(pad)or count>65536 or len(body)!=64+80*count:raise ValueError('Invalid normalization container')
 classes={};other=[];hist={};status_counts=[0,0,0]
 for pos in range(count):
  if pos%8192==0:check()
  r=memoryview(body)[64+pos*80:64+(pos+1)*80];index=int.from_bytes(r[:8],'big');status,q=r[8],r[9]
  if index!=first+pos or status>2 or q>k:raise ValueError('Invalid ordinal/status')
  status_counts[status]+=1;hist[q]=hist.get(q,0)+1
  if status==1:
   key=bytes(r[20:52]);classes.setdefault(key,index)
  if status==2:other.append(index)
 wanted=b''.join(key+index.to_bytes(8,'big')for key,index in sorted(classes.items()))
 if pathlib.Path(bounded).read_bytes()!=wanted or pathlib.Path(unsupported).read_bytes()!=b''.join(i.to_bytes(8,'big')for i in other):raise ValueError('Exact extracted key/representative or unsupported stream differs')
 return dict(n=n,k=k,first=first,count=count,bounded_occurrences=status_counts[1],bounded_unique=len(classes),unsupported=status_counts[2],intrinsic_counts={str(k):v for k,v in sorted(hist.items())})
def records(path):
 previous=None
 with pathlib.Path(path).open('rb',buffering=1<<20)as f:
  while row:=f.read(40):
   if len(row)!=40 or previous is not None and previous>=row[:32]:raise ValueError('Source key stream is not strictly ordered')
   previous=row[:32];yield(row[:32],int.from_bytes(row[32:],'big'))
def union(claimed,inputs,check=lambda:None):
 if not 1<=len(inputs)<=512:raise ValueError('Bounded1..512 input sources required')
 merged=heapq.merge(*(records(p)for p in inputs));pending=None;count=occurrences=0
 with pathlib.Path(claimed).open('rb',buffering=1<<20)as out:
  for key,index in merged:
   occurrences+=1
   if occurrences%8192==0:check()
   if pending is None:pending=(key,index)
   elif key==pending[0]:pending=(key,min(index,pending[1]))
   else:
    if out.read(40)!=pending[0]+pending[1].to_bytes(8,'big'):raise ValueError('Exact union or minimum representative differs')
    count+=1;pending=(key,index)
  if pending is not None:
   if out.read(40)!=pending[0]+pending[1].to_bytes(8,'big'):raise ValueError('Final key differs')
   count+=1
  if out.read(1):raise ValueError('Extra union output')
 return dict(unique=count,occurrences=occurrences,sources=len(inputs))
