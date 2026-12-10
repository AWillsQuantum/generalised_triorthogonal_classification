"""Independent original-source to sorted-leaf audit. No producer imports.

Native marked keys and automorphism orders rely on the pinned, separately
reviewed native canonicalizer. Source bytes, parent incidence, exact key union
and all coverage in this certificate are independently replayed here.
"""
import argparse,hashlib,io,json,os,signal,subprocess,tempfile,time
from math import factorial
from pathlib import Path
import zstandard
HERE=Path(__file__).resolve().parent
def sha(p):
 with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def pin(path,expected):
 if sha(path)!=expected:raise ValueError('Caller-pinned evidence changed: '+str(path))
def budget(deadline):
 if time.monotonic()>deadline:raise TimeoutError('Independent distributed audit deadline')
def sources():return{p.name:sha(p)for p in(HERE/'replay_leaf.py',HERE/'audit.cpp',HERE/'physical_pinned.cpp',HERE/'build.py')}
def checker(path,build_pin):
 receipt=path.with_suffix('.build.json');pin(receipt,build_pin);r=json.loads(receipt.read_bytes())
 expected={name:sha(HERE/name)for name in('audit.cpp','physical_pinned.cpp','build.py')}
 if r['schema']!='d2-projective-sorted-union-independent-build-v1'or r['inputs']['sources']!=expected or r['binary_sha256']!=sha(path):raise ValueError('Wrong independent checker build/source identity')
 return dict(binary_sha256=r['binary_sha256'],build_sha256=build_pin,sources=expected)
def run(command,deadline):
 budget(deadline);p=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  out,err=p.communicate(timeout=max(.01,deadline-time.monotonic()))
  if p.returncode:raise ValueError('Independent exact checker failed: '+err.decode(errors='replace')[-4096:])
  budget(deadline);return json.loads(out)
 finally:
  try:os.killpg(p.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  p.wait()
def interrupt(signum,frame):raise InterruptedError('Independent audit interrupted')
def publish(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():raise ValueError('Fresh immutable audit required')
 with tempfile.NamedTemporaryFile(prefix='.'+path.name,dir=path.parent,delete=False)as f:f.write(packed(value));temporary=Path(f.name)
 try:
  os.link(temporary,path)
 finally:temporary.unlink()
def context(a):
 for path,expected in((a.index,a.index_sha256),(a.campaign/'campaign.json',a.campaign_sha256),(a.leaf/'manifest.json',a.leaf_sha256),(a.parent_audit,a.parent_audit_sha256)):pin(path,expected)
 index=json.loads(a.index.read_bytes());campaign=json.loads((a.campaign/'campaign.json').read_bytes());leaf=json.loads((a.leaf/'manifest.json').read_bytes());ancestry=json.loads(a.parent_audit.read_bytes())
 n,k=index['n'],index['k'];unit=(1<<n)-1;domain=campaign['domain'];identity=leaf['contract']['identity']['original']
 if(index['schema']!='d2-projective-parent-range-index-v1'or campaign['schema']!='d2-projective-compressed-campaign-v1'or leaf['schema']!='d2-distributed-compact-leaf-v1'
   or not 8<=n<=32 or n%2 or not 1<=k<n//2 or domain['n']!=n or domain['k']!=k or domain['check_rows']!=[unit]
   or campaign['index_sha256']!=a.index_sha256 or identity['index_sha256']!=a.index_sha256 or identity['campaign_sha256']!=a.campaign_sha256 or identity['domain']!=domain
   or identity['representative_rule']!='canonical-full-rref-drop-leading-row-unit-v1'or identity['key_words']!=k+3 or identity['record_bytes']!=4*(k+3)+16):raise ValueError('Wrong independent leaf scope')
 levels=[x for x in ancestry['levels']if(x['n'],x['k'])==(n,k+1)]
 if ancestry['status']!='PASS'or len(levels)!=1 or levels[0]['proof_sha256']!=index['source']['proof_sha256']or levels[0]['ledger_sha256']!=index['source']['ledger_sha256']or a.parent_audit_sha256!=index['parent_ancestry_audit_sha256']:raise ValueError('Parent trust root mismatch')
 pin(a.parent.with_suffix('.proof.json'),index['source']['proof_sha256'])
 if a.parent.stat().st_size!=index['ledger_bytes']:raise ValueError('Wrong parent size')
 pin(a.native_worker,domain['worker_sha256']);pin(a.native_worker.with_suffix('.build.json'),domain['build_sha256'])
 build=json.loads(a.native_worker.with_suffix('.build.json').read_bytes())
 if build['schema']!='d2-projective-descent-build-v1'or build['binary_sha256']!=domain['worker_sha256']:raise ValueError('Wrong source-audited native build receipt')
 ids=leaf['range_ids']
 if not ids or len(ids)>128 or ids!=sorted(set(ids))or ids[0]<0 or ids[-1]>=len(index['ranges'])or ids!=leaf['contract']['range_ids']or[x['range_id']for x in leaf['parts']]!=ids:raise ValueError('Invalid exact leaf range authority')
 end=offset=0
 for r in index['ranges']:
  if r['start']!=end or r['offset']!=offset or not 0<r['count']<=512:raise ValueError('Parent index is not gap-free')
  end+=r['count'];offset+=r['bytes']
 if end!=index['parent_count']or offset!=index['ledger_bytes']:raise ValueError('Incomplete full parent index')
 pin(a.leaf/'union.bin',leaf['union_sha256']);pin(a.leaf/'independent.json',leaf['independent_sha256'])
 if(a.leaf/'union.bin').stat().st_size!=leaf['unique']*(4*(k+3)+16):raise ValueError('Wrong claimed union size')
 return index,campaign,leaf
def parent_slice(stream,entry,n,k):
 stream.seek(entry['offset']);body=stream.read(entry['bytes'])
 if hashlib.sha256(body).hexdigest()!=entry['sha256']:raise ValueError('Changed certified parent slice')
 rows=[json.loads(x)for x in body.splitlines()]
 if len(rows)!=entry['count']:raise ValueError('Parent count differs')
 payload=hashlib.sha256();mass=incidence=forms=0;order=factorial(n)
 for row in rows:
  logical=row['logical_rows'];weight=row['orbit_size']
  if len(logical)!=k+1 or row['automorphism_order']*weight!=order or weight<=0 or any(type(v)is not int or not 0<v<1<<n for v in logical):raise ValueError('Invalid source-parent row/weight')
  payload.update((' '.join(map(str,logical))+'\n').encode());columns=[sum(((logical[i]>>j)&1)<<i for i in range(k+1))for j in range(n)]
  if len(set(columns))!=n:raise ValueError('Source parent is not projective')
  forbidden={columns[i]^columns[j]for i in range(n)for j in range(i)};admissible=(1<<(k+1))-1-len(forbidden)
  mass+=weight;forms+=admissible;incidence+=weight*admissible
 if payload.hexdigest()!=entry['payload_sha256']or(mass,forms,incidence)!=(entry['mass'],entry['admissible_functionals'],entry['weighted_incidence']):raise ValueError('Independent parent payload/incidence differs')
 return mass,forms,incidence
def native_stream(source,listed,entry,index,domain,target,deadline):
 n,k=index['n'],index['k'];order=factorial(n);unit=(1<<n)-1;rp=source.with_suffix('.receipt.json');receipt=json.loads(rp.read_bytes())
 inputs=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
 if(receipt['schema']!='d2-projective-native-zstd-v1'or receipt['native']['inputs']!=inputs or receipt['storage_source_sha256']!=index['sources']['storage.py']
   or receipt['storage']['codec']!='zstandard'or receipt['storage']['level']!=3 or sha(rp)!=listed['receipt_sha256']or sha(source)!=receipt['storage']['compressed_sha256']
   or source.stat().st_size!=receipt['storage']['compressed_bytes']or listed['compressed_sha256']!=receipt['storage']['compressed_sha256']):raise ValueError('Original native binding differs')
 raw_digest=hashlib.sha256();encoded_digest=hashlib.sha256();raw_bytes=lines=count=0;previous=None;footer=None
 with source.open('rb')as zf,zstandard.ZstdDecompressor().stream_reader(zf,read_across_frames=True)as reader,io.BufferedReader(reader,buffer_size=1<<20)as decoded,target.open('xb')as out:
  while line:=decoded.readline(1<<20):
   if not line.endswith(b'\n')or footer is not None:raise ValueError('Invalid terminal native stream')
   raw_digest.update(line);raw_bytes+=len(line);lines+=1
   if raw_bytes>receipt['storage']['raw_bytes']:raise ValueError('Decoded native bound exceeded')
   row=json.loads(line)
   if row['kind']=='projective_complete':footer=row;continue
   key=row['key'];aut=row['automorphism_order']
   if(row['kind']!='projective_orbit'or len(key)!=k+3 or key[:2]!=[n+256+65536*k,unit]or any(type(x)is not int or not 0<x<=unit for x in key[2:])
      or type(aut)is not int or aut<=0 or aut>=1<<128 or aut*row['orbit_size']!=order or len(row['logical_rows'])!=k):raise ValueError('Malformed original canonical flag')
   exact=b''.join(x.to_bytes(4,'big')for x in key)
   if previous is not None and exact<=previous:raise ValueError('Native keys are not strictly ordered')
   previous=exact;encoded=exact+aut.to_bytes(16,'big');out.write(encoded);encoded_digest.update(encoded);count+=1
   if count%8192==0:budget(deadline)
 required=dict(kind='projective_complete',input_orbits=entry['count'],input_projective_orbits=entry['count'],input_projective_mass=entry['mass'],support_order=order,
  distinct_projective_orbits=count,admissible_functionals=entry['admissible_functionals'],weighted_incidence=entry['weighted_incidence'])
 if(footer!=receipt['footer']or any(footer.get(x)!=v for x,v in required.items())or raw_digest.hexdigest()!=receipt['native']['output_sha256']or raw_digest.hexdigest()!=listed['native_sha256']
   or raw_bytes!=receipt['storage']['raw_bytes']or lines!=receipt['storage']['lines']or count!=listed['occurrences']or encoded_digest.hexdigest()!=listed['encoded_sha256']or target.stat().st_size!=listed['encoded_bytes']):raise ValueError('Native byte/encoding/footer replay differs')
 return dict(range_id=listed['range_id'],receipt_sha256=sha(rp),compressed_sha256=receipt['storage']['compressed_sha256'],native_sha256=raw_digest.hexdigest(),encoded_sha256=encoded_digest.hexdigest(),occurrences=count)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('index','campaign','parent','leaf','parent_audit','native_worker','audit_worker','scratch','output'):p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
 for name in('index','campaign','leaf','parent_audit','audit_build'):p.add_argument('--'+name.replace('_','-')+'-sha256',required=True)
 p.add_argument('--seconds',type=float,default=3600);p.add_argument('--maximum-temporary-gib',type=int,default=8);a=p.parse_args();started=time.monotonic();deadline=started+a.seconds
 if a.seconds<=0 or a.maximum_temporary_gib<=0 or a.output.exists():raise ValueError('Fresh immutable output and finite budgets required')
 for s in(signal.SIGTERM,signal.SIGINT):signal.signal(s,interrupt)
 index,campaign,leaf=context(a);native_checker=checker(a.audit_worker,a.audit_build_sha256);n,k=index['n'],index['k'];a.scratch.mkdir(parents=True,exist_ok=True)
 estimate=sum(x['encoded_bytes']for x in leaf['parts'])
 import shutil
 if estimate+(1<<28)>min(a.maximum_temporary_gib*2**30,shutil.disk_usage(a.scratch).free):raise ValueError('Insufficient bounded audit scratch')
 parts=[];observed_mass=observed_incidence=0
 with tempfile.TemporaryDirectory(prefix='.source-leaf-',dir=a.scratch)as temporary,a.parent.open('rb')as parent:
  paths=[]
  for number,listed in zip(leaf['range_ids'],leaf['parts'],strict=True):
   budget(deadline);entry=index['ranges'][number];mass,forms,incidence=parent_slice(parent,entry,n,k);observed_mass+=mass;observed_incidence+=incidence
   target=Path(temporary)/f'{number:06}.bin';source=a.campaign/f'q{k:02}-parts-zstd'/f"{entry['start']:09}-{entry['count']:05}.jsonl.zst"
   parts.append(native_stream(source,listed,entry,index,campaign['domain'],target,deadline));paths.append(target)
  checked=run([str(a.audit_worker.resolve()),str(n),str(k),str((a.leaf/'union.bin').resolve()),*map(str,paths)],deadline)
  if checked['status']!='PASS'or checked['unique']!=leaf['unique']or checked['occurrences']!=sum(x['occurrences']for x in parts)or checked['occurrences']!=leaf['original_occurrences']:raise ValueError('Independent exact source-leaf union differs')
  for path,record in zip(paths,parts,strict=True):pin(path,record['encoded_sha256'])
 pin(a.leaf/'manifest.json',a.leaf_sha256);pin(a.leaf/'union.bin',leaf['union_sha256']);budget(deadline)
 result=dict(schema='d2-distributed-independent-source-leaf-v1',status='PASS',scope='Exact selected original range bytes, independently recomputed parent incidence, and full-key/Aut union. Native key and Aut semantics rely on the separately source-audited pinned canonicalizer; this is not whole-domain coverage.',
  n=n,k=k,index_sha256=a.index_sha256,campaign_sha256=a.campaign_sha256,leaf_sha256=a.leaf_sha256,parent_audit_sha256=a.parent_audit_sha256,parent_ledger_sha256=index['source']['ledger_sha256'],parent_proof_sha256=index['source']['proof_sha256'],
  native_worker_sha256=campaign['domain']['worker_sha256'],native_build_sha256=campaign['domain']['build_sha256'],range_ids=leaf['range_ids'],parts=parts,original_occurrences=checked['occurrences'],unique=checked['unique'],union_sha256=leaf['union_sha256'],projective_mass=checked['projective_mass'],selected_parent_mass=observed_mass,selected_parent_incidence=observed_incidence,independent_checker=native_checker,sources=sources(),seconds=time.monotonic()-started)
 publish(a.output,result);print(json.dumps(dict(status='PASS',ranges=len(parts),occurrences=checked['occurrences'],unique=checked['unique'],seconds=result['seconds'])))
if __name__=='__main__':main()
