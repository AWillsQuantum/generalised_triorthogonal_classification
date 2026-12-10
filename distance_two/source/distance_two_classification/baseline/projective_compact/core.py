"""Pinned compact-union contracts, immutable publication and native controls."""
import hashlib,importlib.util,json,os,subprocess,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPRESENTATIVE='canonical-full-rref-drop-leading-row-unit-v1'
def sha(path):
 with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(value):return(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(path,body):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():
  if path.read_bytes()!=body:raise ValueError('Changed immutable artifact: '+str(path))
  return
 temporary=path.with_name(path.name+'.building-'+str(os.getpid()))
 try:temporary.write_bytes(body);temporary.replace(path)
 finally:temporary.unlink(missing_ok=True)
def sources():return{name:sha(HERE/name)for name in('core.py','partition.py','reduce.py','compact.cpp','build.py')}
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
def context(a):
 if sha(a.index)!=a.index_sha256 or sha(a.campaign/'campaign.json')!=a.campaign_sha256:raise ValueError('Caller-pinned index or native campaign changed')
 index=json.loads(a.index.read_bytes());campaign=json.loads((a.campaign/'campaign.json').read_bytes())
 frozen=module('compressed_common',a.compressed_package/'common.py')
 old=frozen.load_producer(a.producer,a.producer_manifest_sha256);old.process_control.install_handlers()
 if (index['schema']!='d2-projective-parent-range-index-v1' or index['sources']!=frozen.source_hashes()
   or campaign['schema']!='d2-projective-compressed-campaign-v1' or campaign['index_sha256']!=a.index_sha256
   or campaign['sources']!=index['sources'] or index['producer_manifest_sha256']!=a.producer_manifest_sha256):raise ValueError('Wrong compressed source/index binding')
 n,k=index['n'],index['k'];domain=frozen.native_identity(old,a.native_worker,n,k,index['source'])
 if campaign['domain']!=domain or not 8<=n<=32 or n%2 or not 1<=k<n//2:raise ValueError('Unsupported native domain')
 start=offset=mass=incidence=0
 for row in index['ranges']:
  if row['start']!=start or row['offset']!=offset or not 1<=row['count']<=512:raise ValueError('Parent range gap/overlap')
  start+=row['count'];offset+=row['bytes'];mass+=row['mass'];incidence+=row['weighted_incidence']
 if (start,offset,mass,incidence)!=(index['parent_count'],index['ledger_bytes'],index['parent_mass'],index['child_weighted_incidence']):raise ValueError('Incomplete indexed parent union')
 if index['child_extension_count']!=(1<<(n-2-2*k))-1 or incidence!=index['child_extension_count']*index['expected_child_projective_mass']:raise ValueError('Wrong projective incidence')
 if a.buckets<1 or a.buckets>256 or a.buckets&(a.buckets-1)or not 1<=a.shards<=64:raise ValueError('Invalid bounded partition layout')
 identity=dict(schema='d2-projective-compact-input-v1',index_sha256=a.index_sha256,campaign_sha256=a.campaign_sha256,
  domain=domain,buckets=a.buckets,shards=a.shards,key_words=k+3,record_bytes=4*(k+3)+16,
  representative_rule=REPRESENTATIVE,sources=sources(),compressed_sources=index['sources'])
 return index,campaign,identity,old
def common_arguments(p):
 p.add_argument('index',type=Path);p.add_argument('campaign',type=Path);p.add_argument('output',type=Path)
 p.add_argument('--index-sha256',required=True);p.add_argument('--campaign-sha256',required=True)
 p.add_argument('--compressed-package',type=Path,required=True);p.add_argument('--producer',type=Path,required=True)
 p.add_argument('--producer-manifest-sha256',required=True);p.add_argument('--native-worker',type=Path,required=True)
 p.add_argument('--buckets',type=int,default=64);p.add_argument('--shards',type=int,default=32);p.add_argument('--seconds',type=int,default=3600)
def budget(deadline):
 if time.monotonic()>=deadline:raise TimeoutError('Finite compact processing deadline exhausted')
def build_identity(worker):
 p=worker.with_suffix('.build.json');b=json.loads(p.read_bytes())
 if(b['schema']!='d2-projective-compact-build-v1' or b['binary_sha256']!=sha(worker)
  or b['inputs']['sources']!={name:sha(HERE/name)for name in('compact.cpp','build.py')}):raise ValueError('Wrong compact native build')
 return dict(binary_sha256=sha(worker),build_sha256=sha(p),sources=b['inputs']['sources'])
def call(old,command,deadline):
 budget(deadline);p=old.process_control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
 try:
  stdout,stderr=p.communicate(timeout=max(.01,deadline-time.monotonic()))
  if p.returncode:raise RuntimeError('Compact native failure: '+stderr.decode(errors='replace')[-4096:])
  budget(deadline);return json.loads(stdout)
 finally:old.stop(p);old.process_control.finished(p)
