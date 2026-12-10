"""Hash-bound segmented full-parent ledgers; range work reads only its segment."""
import argparse,hashlib,json,os
from pathlib import Path
import driver
HERE=Path(__file__).resolve().parent

def count_isotropic(n,q):
 if n%2 or n<2 or q<0:raise ValueError('Invalid symplectic dimensions')
 m=n//2-1
 if q>m:return 0
 top=bottom=1
 for i in range(q):top*=(1<<(2*m-i))-(1<<i);bottom*=(1<<q)-(1<<i)
 answer,remainder=divmod(top,bottom)
 if remainder:raise ValueError('Inexact symplectic count')
 return answer

def make_index(parent,directory,segment_size):
 if segment_size<1:raise ValueError('Invalid segment size')
 if directory.exists():raise ValueError('Use a fresh immutable index directory')
 iterator,header,receipt,receipt_hash=driver.checked_parent(parent)
 if header['checks']!=[(1<<header['n'])-1] or header['r']!=1 or header['n']%2:raise ValueError('Production indexed campaign is restricted to unit-check spaces')
 temporary=directory.with_name(directory.name+'.building-'+str(os.getpid()));temporary.mkdir(parents=True)
 segments=[];stream=None;start=count=weighted=0
 try:
  for row in iterator:
   if stream is None:
    start=count;name=f'segment-{len(segments):06}.jsonl';path=temporary/name;stream=path.open('w')
   stream.write(json.dumps(row,separators=(',',':'))+'\n');count+=1;weighted+=row['orbit_size']
   if count-start==segment_size:
    stream.close();stream=None;segments.append(dict(file=name,start=start,stop=count,sha256=driver.digest(path)))
  if stream:
   stream.close();stream=None;segments.append(dict(file=name,start=start,stop=count,sha256=driver.digest(path)))
  if count!=header['orbit_count'] or weighted!=count_isotropic(header['n'],header['q']):raise ValueError('Complete parent census failed')
  if count==0:raise ValueError('Empty unit parent level is not a production augmentation domain')
  index=dict(schema='d2-full-parent-segment-index-v1',parent_sha256=receipt['stdout_sha256'],parent_receipt_sha256=receipt_hash,parent_header=header,parent_scope=receipt['scope'],parent_worker_sha256=receipt['worker_sha256'],indexer_sha256=driver.digest(__file__),driver_sha256=driver.digest(HERE/'driver.py'),segment_size=segment_size,weighted_subspaces=weighted,segments=segments)
  driver.atomic_json(temporary/'index.json',index);driver.atomic_json(temporary/'parent.receipt.json',receipt)
  # Keep the byte-exact original receipt too: parent receipt hashes must survive relocation.
  (temporary/'parent.receipt.original.json').write_bytes(parent.with_suffix('.receipt.json').read_bytes())
  directory.parent.mkdir(parents=True,exist_ok=True);temporary.replace(directory)
 finally:
  if stream:stream.close()
 return index

def read_index(path):
 index=json.loads(path.read_text());header=index['parent_header']
 if index['schema']!='d2-full-parent-segment-index-v1' or index['indexer_sha256']!=driver.digest(__file__) or index['driver_sha256']!=driver.digest(HERE/'driver.py'):raise ValueError('Changed index source/schema')
 receipt_path=path.parent/'parent.receipt.original.json';receipt=json.loads(receipt_path.read_text())
 if driver.digest(receipt_path)!=index['parent_receipt_sha256'] or receipt['stdout_sha256']!=index['parent_sha256'] or receipt['header']!=header or receipt['worker_sha256']!=index['parent_worker_sha256']:raise ValueError('Index parent provenance differs')
 if header['checks']!=[(1<<header['n'])-1] or header['r']!=1 or index['weighted_subspaces']!=count_isotropic(header['n'],header['q']):raise ValueError('Index symplectic census differs')
 boundary=0
 for segment in index['segments']:
  if segment['start']!=boundary or not boundary<segment['stop']<=header['orbit_count'] or Path(segment['file']).name!=segment['file']:raise ValueError('Index ranges overlap or have gaps')
  boundary=segment['stop']
 if boundary!=header['orbit_count']:raise ValueError('Index omits parents')
 return index

def shard(worker,index_path,segment_id,output,filter_mode='on',seconds=300):
 index=read_index(index_path);header=index['parent_header'];segment=index['segments'][segment_id];path=index_path.parent/segment['file']
 if driver.digest(path)!=segment['sha256']:raise ValueError('Parent segment hash changed')
 start,stop=segment['start'],segment['stop']
 def lines():
  with path.open() as f:
   count=start;previous=None
   for line in f:
    row=json.loads(line);key=tuple(row['key'])
    if row['kind']!='orbit' or row['id']!=count or len(row['rows'])!=header['q'] or row['automorphism_order']*row['orbit_size']!=header['support_order'] or (previous is not None and key<=previous):raise ValueError('Invalid parent segment')
    previous=key;count+=1
    yield ' '.join(map(str,[row['id'],*row['rows']]))+'\n'
   if count!=stop:raise ValueError('Truncated parent segment')
 args=['shard',header['n'],header['q']+1,header['orbit_count'],start,stop,filter_mode,*header['checks']]
 info=driver.native(worker,args,output,lines(),seconds)
 with output.open() as f:
  child_header=json.loads(next(f));previous=None;count=0;stats=None
  for line in f:
   row=json.loads(line)
   if row['kind']=='statistics':stats=row;continue
   key=tuple(row['key'])
   if stats is not None or row['kind']!='orbit' or row['id']!=count or (previous is not None and key<=previous) or not start<=row['parent_id']<stop or row['automorphism_order']*row['orbit_size']!=header['support_order']:raise ValueError('Invalid child shard')
   previous=key;count+=1
 if stats is None or any(stats[k]!=v for k,v in dict(start=start,stop=stop,filter=filter_mode,parent_count=header['orbit_count']).items()):raise ValueError('Shard coverage mismatch')
 if child_header['kind']!='shard' or child_header['schema']!='d2-full-orbit-ledger-v1' or count!=child_header['orbit_count'] or child_header['q']!=header['q']+1 or any(child_header[k]!=header[k] for k in ('n','r','checks','support_order','quotient_dimension')):raise ValueError('Child header differs')
 info.update(schema='d2-orbit-parent-shard-receipt-v1',parent_sha256=index['parent_sha256'],parent_receipt_sha256=index['parent_receipt_sha256'],parent_count=header['orbit_count'],start=start,stop=stop,filter=filter_mode,header=child_header,statistics=stats,index_sha256=driver.digest(index_path),segment_id=segment_id,segment_sha256=segment['sha256'],indexed_driver_sha256=driver.digest(__file__))
 driver.atomic_json(output.with_suffix('.receipt.json'),info);return info

def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
 a=sub.add_parser('index');a.add_argument('parent',type=Path);a.add_argument('directory',type=Path);a.add_argument('--segment-size',type=int,default=1024)
 a=sub.add_parser('shard');a.add_argument('index',type=Path);a.add_argument('segment',type=int);a.add_argument('output',type=Path);a.add_argument('--worker',type=Path,required=True);a.add_argument('--filter',choices=['on','off'],default='on');a.add_argument('--seconds',type=int,default=600)
 a=p.parse_args();result=make_index(a.parent,a.directory,a.segment_size) if a.mode=='index' else shard(a.worker,a.index,a.segment,a.output,a.filter,a.seconds)
 print(json.dumps(dict(mode=a.mode,segments=len(result['segments']) if a.mode=='index' else 1,weighted_subspaces=result.get('weighted_subspaces'),stdout_sha256=result.get('stdout_sha256'))))
if __name__=='__main__':main()
