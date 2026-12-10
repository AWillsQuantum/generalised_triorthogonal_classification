"""Publish the complete independently certified fixed physical corpus."""
import argparse,fcntl,hashlib,json,os,shutil,signal,subprocess,tempfile,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in('index','union','ancestry','worker','output'):p.add_argument('--'+key,type=Path,required=True)
 for key in('index','union','ancestry','build'):p.add_argument('--'+key+'-sha256',required=True)
 p.add_argument('--seconds',type=float,default=1800);p.add_argument('--partial',action='store_true',help='Explicit selected-source discovery cohort; never global completeness');a=p.parse_args();start=time.monotonic();deadline=start+a.seconds
 if a.seconds<=0 or a.output.exists():raise ValueError('Fresh publication and finite budget required')
 def budget():
  if time.monotonic()>deadline:raise TimeoutError('Finite fixed publication deadline')
 def interrupt(*_):raise InterruptedError('Fixed publication interrupted')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
 for path,pin in((a.index,a.index_sha256),(a.union/'manifest.json',a.union_sha256),(a.ancestry,a.ancestry_sha256),(a.worker.with_suffix('.build.json'),a.build_sha256)):
  if sha(path)!=pin:raise ValueError('Caller-pinned fixed source changed')
 index=json.loads(a.index.read_bytes());union=json.loads((a.union/'manifest.json').read_bytes());cert=json.loads(a.ancestry.read_bytes());build=json.loads(a.worker.with_suffix('.build.json').read_bytes());n,k=index['n'],index['k']
 if(build['schema']!='d2-distributed-fixed-export-build-v1'or build['binary_sha256']!=sha(a.worker)or build['inputs']['sources']!={name:sha(HERE/name)for name in('export.cpp','build_export.py')}):raise ValueError('Exporter source/binary changed')
 if(cert['schema']!='d2-distributed-independent-union-v1'or cert['status']!='PASS'or cert['complete_projective_unit_sector']==a.partial or cert['index_sha256']!=a.index_sha256
    or cert['union_manifest_sha256']!=a.union_sha256 or (not a.partial and(cert['range_ids']!=list(range(len(index['ranges'])))or cert['projective_mass']!=index['expected_child_projective_mass']))
    or cert['unique']!=union['unique']or cert['union_sha256']!=union['union_sha256']or cert['ranks_sha256']!=union['ranks_sha256']):raise ValueError('Complete independently certified ancestry required')
 for name,pin in(('union.bin',cert['union_sha256']),('ranks.bin',cert['ranks_sha256'])):
  if sha(a.union/name)!=pin:raise ValueError('Certified binary corpus changed')
 a.output.parent.mkdir(parents=True,exist_ok=True);lock=a.output.with_suffix('.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 temporary=Path(tempfile.mkdtemp(prefix='.'+a.output.name+'-',dir=a.output.parent));process=None
 try:
  logical=temporary/f'q{k:02}-logical-u32be.bin';budget();process=subprocess.Popen([str(a.worker.resolve()),str(n),str(k),str(a.union/'union.bin'),str(a.union/'ranks.bin'),str(logical)],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  out,err=process.communicate(timeout=max(.01,deadline-time.monotonic()))
  if process.returncode:raise ValueError('Fixed exporter failed: '+err.decode(errors='replace')[-4096:])
  result=json.loads(out)
  if result['records']!=cert['unique']or result['intrinsic_counts']!=cert['intrinsic_counts']or logical.stat().st_size!=4*k*cert['unique']:raise ValueError('Fixed physical count/rank differs')
  for source,name in((a.union/'union.bin',f'q{k:02}-canonical.bin'),(a.union/'ranks.bin',f'q{k:02}-intrinsic-u8.bin'),(a.index,'parent-index.json'),(a.ancestry,'ancestry-audit.json'),(a.union/'manifest.json','union-manifest.json')):
   budget();target=temporary/name
   try:os.link(source,target)
   except OSError:shutil.copyfile(source,target)
   if sha(source)!=sha(target):raise ValueError('Fixed publication copy differs')
  def record(name,bytes_per_record,encoding):return dict(file=name,sha256=sha(temporary/name),records=cert['unique'],bytes_per_record=bytes_per_record,encoding=encoding)
  proof=dict(schema='d2-projective-distributed-fixed-cohort-v1'if a.partial else'd2-projective-distributed-fixed-complete-v1',n=n,k=k,check_rows=[(1<<n)-1],complete_projective_unit_sector=not a.partial,representative_rule='canonical-full-rref-drop-leading-row-unit-v1',projective_orbits=cert['unique'],projective_mass=cert['projective_mass'],intrinsic_counts=cert['intrinsic_counts'],weighted_parent_incidence=cert['selected_parent_incidence'],child_upper_extension_count=index['child_extension_count'],expected_projective_mass=None if a.partial else index['expected_child_projective_mass'],global_expected_projective_mass=index['expected_child_projective_mass'],coverage=dict(index_file='parent-index.json',index_sha256=a.index_sha256,range_count=len(cert['range_ids']),global_range_count=len(index['ranges']),range_ids=cert['range_ids']),ancestry=dict(file='ancestry-audit.json',sha256=a.ancestry_sha256,schema=cert['schema']),union_manifest=dict(file='union-manifest.json',sha256=a.union_sha256),parent_ancestry_audit_sha256=cert['parent_audit_sha256'],parent_ledger_sha256=cert['parent_ledger_sha256'],parent_proof_sha256=cert['parent_proof_sha256'],canonical_records=record(f'q{k:02}-canonical.bin',4*(k+3)+16,'big-endian uint32 marked-key words, followed by big-endian uint128 Aut'),logical_records=record(logical.name,4*k,'big-endian uint32 logical row masks in canonical-key order'),rank_records=record(f'q{k:02}-intrinsic-u8.bin',1,'intrinsic tensor dimension in the same canonical-key order'),execution_provenance=dict(build_sha256=a.build_sha256,worker_sha256=build['binary_sha256'],sources={name:sha(HERE/name)for name in('export.cpp','build_export.py','publish_fixed.py')}),scope=('Selected-source exact projective cohort for positive discovery only; no global completeness, absence or full-isotropic claim.'if a.partial else'All projective unit-check isotropic flags, including zero and degenerate outputs. No full-isotropic census is asserted.')+' Flag provenance is the independently audited original-range union; logical bytes are its deterministic full-RREF complement.')
  budget();(temporary/f'q{k:02}-fixed.proof.json').write_bytes(packed(proof));temporary.replace(a.output);print(json.dumps(dict(status='PASS',projective_orbits=cert['unique'],proof_sha256=sha(a.output/f'q{k:02}-fixed.proof.json'),seconds=time.monotonic()-start)))
 finally:
  if process is not None:
   try:os.killpg(process.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   process.wait()
  if temporary.exists():shutil.rmtree(temporary)
if __name__=='__main__':main()
