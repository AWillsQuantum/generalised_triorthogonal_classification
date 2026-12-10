"""Resumable lossless byte-shuffle/zstd transport; canonical input stays untouched.

Prepare pins the original complete bytes once. Disjoint encoders checkpoint
independent chunks. Seal replays ALL restored bytes and requires the original
full SHA before claiming complete coverage. Restore requires an external seal
pin and never overwrites a different completed target.
"""
import argparse,ctypes,fcntl,hashlib,json,os,pathlib,tempfile,time
import zstandard as zstd
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def atomic(path,body):
 fd,name=tempfile.mkstemp(prefix='.'+path.name+'.writing-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb')as f:f.write(body);f.flush();os.fsync(f.fileno())
  os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)
def immutable(path,body):
 if path.exists():assert path.read_bytes()==body,'Existing immutable data differs';return
 atomic(path,body)
def sources():return{p.name:sha(p)for p in[pathlib.Path(__file__).resolve(),H/'shuffle.cpp']}
def library(path):
 receipt=path.with_suffix(path.suffix+'.build.json');b=read(receipt);assert b['schema']=='d2-canonical-transfer-shuffle-build-v1'and sha(path)==b['binary_sha256']and b['sources']=={p.name:sha(p)for p in[H/'shuffle.cpp',H/'build.py']};lib=ctypes.CDLL(str(path.resolve()));lib.shuffle72.argtypes=[ctypes.c_char_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,ctypes.c_int];lib.shuffle72.restype=ctypes.c_int;return lib,dict(binary_sha256=sha(path),build_sha256=sha(receipt))
def transform(lib,body,records,inverse):
 assert len(body)==records*72;output=ctypes.create_string_buffer(len(body));assert lib.shuffle72(body,output,records,0,int(inverse))==0;return output.raw
def identity(folder,pin):
 path=folder/'identity.json';assert sha(path)==pin;v=read(path);assert v['schema']=='d2-canonical72-byte-shuffle-transport-v1'and v['filter']=='byte-transpose72-v1'and v['bytes_per_record']==72 and v['source_bytes']==72*v['records']and v['producer_sources']==sources()and 1<=v['chunk_records']<=1048576 and v['zstd_level']==1
 assert v['chunks']==(v['records']+v['chunk_records']-1)//v['chunk_records'];return v
def chunk_spec(v,i):
 assert 0<=i<v['chunks'];first=i*v['chunk_records'];count=min(v['chunk_records'],v['records']-first);return first,count
def chunk_paths(folder,i):return(folder/f'chunk-{i:08d}.zst',folder/f'chunk-{i:08d}.json')
def decoded(folder,v,pin,i,lib,receipt_pin=None):
 data,path=chunk_paths(folder,i)
 if receipt_pin is not None:assert sha(path)==receipt_pin
 r=read(path);first,count=chunk_spec(v,i);assert r['schema']=='d2-canonical72-transport-chunk-v1'and r['identity_sha256']==pin and(r['index'],r['first_record'],r['records'])==(i,first,count)and r['raw_bytes']==count*72 and r['compressed_bytes']==data.stat().st_size and sha(data)==r['compressed_sha256']
 compressed=data.read_bytes();assert zstd.frame_content_size(compressed)==count*72
 encoded=zstd.ZstdDecompressor().decompress(compressed,max_output_size=count*72,allow_extra_data=False);assert len(encoded)==count*72;raw=transform(lib,encoded,count,True);assert hashlib.sha256(raw).hexdigest()==r['raw_sha256'];return raw,r
def prepare(a):
 assert a.source.stat().st_size%72==0 and sha(a.source)==a.source_sha256 and 1<=a.chunk_records<=1048576;a.folder.mkdir(parents=True,exist_ok=True);records=a.source.stat().st_size//72;v=dict(schema='d2-canonical72-byte-shuffle-transport-v1',filter='byte-transpose72-v1',bytes_per_record=72,source_bytes=records*72,source_sha256=a.source_sha256,records=records,chunk_records=a.chunk_records,chunks=(records+a.chunk_records-1)//a.chunk_records,zstd_level=1,producer_sources=sources(),scope='Lossless opaque record transport only. Scientific canonical bytes and their order are unchanged; completion requires the whole restored SHA at seal/restore.')
 immutable(a.folder/'identity.json',packed(v));print(json.dumps(dict(identity_sha256=sha(a.folder/'identity.json'),records=records,chunks=v['chunks'])))
def encode(a):
 v=identity(a.folder,a.identity_sha256);assert a.source.stat().st_size==v['source_bytes'];lib,build=library(a.library);end=v['chunks']if a.count is None else a.first+a.count;assert 0<=a.first<=end<=v['chunks'];new=reused=0
 with a.source.open('rb')as f:
  for i in range(a.first,end):
   first,count=chunk_spec(v,i);data,receipt=chunk_paths(a.folder,i)
   with(a.folder/f'chunk-{i:08d}.lock').open('a')as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);f.seek(first*72);raw=f.read(count*72);assert len(raw)==count*72
    if receipt.exists():restored,r=decoded(a.folder,v,a.identity_sha256,i,lib);assert restored==raw;reused+=1;continue
    if data.exists():data.rename(data.with_name(data.name+'.uncommitted-'+str(time.time_ns())))
    filtered=transform(lib,raw,count,False);compressed=zstd.ZstdCompressor(level=1,threads=0,write_checksum=True,write_content_size=True).compress(filtered);r=dict(schema='d2-canonical72-transport-chunk-v1',identity_sha256=a.identity_sha256,index=i,first_record=first,records=count,raw_bytes=len(raw),raw_sha256=hashlib.sha256(raw).hexdigest(),compressed_bytes=len(compressed),compressed_sha256=hashlib.sha256(compressed).hexdigest(),encoder_build=build,zstandard_version=zstd.__version__)
    atomic(data,compressed);immutable(receipt,packed(r));new+=1
 print(json.dumps(dict(new_chunks=new,reused_chunks=reused,complete_requested_range=True)))
def seal(a):
 v=identity(a.folder,a.identity_sha256);lib,build=library(a.library);h=hashlib.sha256();chunks=[];size=0
 for i in range(v['chunks']):
  raw,r=decoded(a.folder,v,a.identity_sha256,i,lib);h.update(raw);size+=len(raw);chunks.append(dict(index=i,receipt_sha256=sha(chunk_paths(a.folder,i)[1]),compressed_sha256=r['compressed_sha256'],raw_sha256=r['raw_sha256'],records=r['records']))
 assert size==v['source_bytes']and h.hexdigest()==v['source_sha256'];m=dict(schema='d2-canonical72-complete-transport-manifest-v1',status='PASS',complete=True,identity_sha256=a.identity_sha256,source_sha256=v['source_sha256'],source_bytes=size,records=v['records'],chunks=chunks,seal_replay_build=build,scope='Every gap-free ordered chunk decoded and unshuffled; full restored bytes match the pinned original SHA256.')
 immutable(a.folder/'manifest.json',packed(m));print(json.dumps(dict(status='PASS',manifest_sha256=sha(a.folder/'manifest.json'),bytes=size)))
def restore(a):
 manifest=a.folder/'manifest.json';assert sha(manifest)==a.manifest_sha256;m=read(manifest);assert m['schema']=='d2-canonical72-complete-transport-manifest-v1'and m['status']=='PASS'and m['complete'];v=identity(a.folder,m['identity_sha256']);assert m['source_sha256']==v['source_sha256']and m['source_bytes']==v['source_bytes']and m['records']==v['records']and[i['index']for i in m['chunks']]==list(range(v['chunks']));lib,build=library(a.library)
 if a.target.exists():assert a.target.stat().st_size==v['source_bytes']and sha(a.target)==v['source_sha256'];print(json.dumps(dict(complete=True,existing_exact_target=True)));return
 a.target.parent.mkdir(parents=True,exist_ok=True);part=a.target.with_name(a.target.name+'.partial');checkpoint=part.with_suffix(part.suffix+'.json');lockpath=part.with_suffix(part.suffix+'.lock')
 with lockpath.open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if checkpoint.exists():state=read(checkpoint);assert state['manifest_sha256']==a.manifest_sha256 and part.exists();completed=state['completed_chunks'];assert 0<=completed<=v['chunks']
  else:assert not part.exists(),'Unbound partial target must be preserved/renamed explicitly';completed=0;part.touch(exist_ok=False);atomic(checkpoint,packed(dict(manifest_sha256=a.manifest_sha256,completed_chunks=0)))
  h=hashlib.sha256();prefix=0
  with part.open('r+b')as f:
   for i in range(completed):
    _,count=chunk_spec(v,i);raw=f.read(count*72);assert len(raw)==count*72 and hashlib.sha256(raw).hexdigest()==m['chunks'][i]['raw_sha256'];h.update(raw);prefix+=len(raw)
   assert f.tell()==prefix;f.truncate(prefix);new=0
   for i in range(completed,v['chunks']):
    if a.maximum_new_chunks is not None and new>=a.maximum_new_chunks:print(json.dumps(dict(complete=False,completed_chunks=i)));return
    raw,r=decoded(a.folder,v,m['identity_sha256'],i,lib,m['chunks'][i]['receipt_sha256']);assert r['raw_sha256']==m['chunks'][i]['raw_sha256']and r['compressed_sha256']==m['chunks'][i]['compressed_sha256'];f.write(raw);f.flush();os.fsync(f.fileno());h.update(raw);atomic(checkpoint,packed(dict(manifest_sha256=a.manifest_sha256,completed_chunks=i+1)));new+=1
   assert f.tell()==v['source_bytes']and h.hexdigest()==v['source_sha256']
  assert not a.target.exists();os.link(part,a.target);part.unlink();print(json.dumps(dict(complete=True,source_sha256=h.hexdigest(),bytes=v['source_bytes'])))
def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
 q=sub.add_parser('prepare');q.add_argument('source',type=pathlib.Path);q.add_argument('folder',type=pathlib.Path);q.add_argument('--source-sha256',required=True);q.add_argument('--chunk-records',type=int,default=1048576)
 q=sub.add_parser('encode');q.add_argument('source',type=pathlib.Path);q.add_argument('folder',type=pathlib.Path);q.add_argument('--identity-sha256',required=True);q.add_argument('--library',type=pathlib.Path,required=True);q.add_argument('--first',type=int,default=0);q.add_argument('--count',type=int)
 q=sub.add_parser('seal');q.add_argument('folder',type=pathlib.Path);q.add_argument('--identity-sha256',required=True);q.add_argument('--library',type=pathlib.Path,required=True)
 q=sub.add_parser('restore');q.add_argument('folder',type=pathlib.Path);q.add_argument('target',type=pathlib.Path);q.add_argument('--manifest-sha256',required=True);q.add_argument('--library',type=pathlib.Path,required=True);q.add_argument('--maximum-new-chunks',type=int)
 a=p.parse_args();assert __debug__
 if a.action=='prepare':prepare(a)
 elif a.action=='encode':encode(a)
 elif a.action=='seal':seal(a)
 else:restore(a)
if __name__=='__main__':main()
