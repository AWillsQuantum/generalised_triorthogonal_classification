"""Publish a stable, complete compact corpus only after pinned ancestry passes."""
import argparse,hashlib,json,os,shutil,tempfile
from pathlib import Path
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(p,h):
 if sha(p)!=h:raise ValueError('Changed externally pinned evidence: '+str(p))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('index','union','ancestry','output'):p.add_argument('--'+name,type=Path,required=True)
 for name in('index','union','ancestry'):p.add_argument('--'+name+'-sha256',required=True)
 a=p.parse_args();pin(a.index,a.index_sha256);pin(a.union/'manifest.json',a.union_sha256);pin(a.ancestry,a.ancestry_sha256)
 ix=json.loads(a.index.read_bytes());u=json.loads((a.union/'manifest.json').read_bytes());v=json.loads(a.ancestry.read_bytes());n,k=ix['n'],ix['k'];ids=list(range(len(ix['ranges'])))
 if(v['schema']!='d2-distributed-independent-union-v1'or v['status']!='PASS'or v['complete_projective_unit_sector']is not True
    or u['schema']!='d2-distributed-compact-union-v1'or u['complete_projective_unit_sector']is not True
    or u['range_ids']!=ids or v['range_ids']!=ids or v['index_sha256']!=a.index_sha256 or v['union_manifest_sha256']!=a.union_sha256
    or (v['n'],v['k'])!=(n,k)or v['parent_audit_sha256']!=ix['parent_ancestry_audit_sha256']
    or v['projective_mass']!=ix['expected_child_projective_mass']or u['projective_mass']!=v['projective_mass']
    or u['unique']!=v['unique']or u['original_occurrences']!=v['original_occurrences']or u['intrinsic_counts']!=v['intrinsic_counts']):raise ValueError('Incomplete or inconsistent certified whole-domain authority')
 for name,field in [('union.bin','union_sha256'),('ranks.bin','ranks_sha256'),('independent.json','independent_sha256')]:pin(a.union/name,u[field])
 if v['union_sha256']!=u['union_sha256']or v['ranks_sha256']!=u['ranks_sha256']:raise ValueError('Certified physical bytes differ')
 native=json.loads((a.union/'independent.json').read_bytes())
 if(native['status']!='PASS'or native['physical_checked']is not True or native['unique']!=u['unique']or native['projective_mass']!=u['projective_mass']or native['intrinsic_counts']!=u['intrinsic_counts']
    or(a.union/'union.bin').stat().st_size!=u['unique']*(4*(k+3)+16)or(a.union/'ranks.bin').stat().st_size!=u['unique']):raise ValueError('Incomplete independent physical replay')
 expected={'compact/manifest.json':a.union_sha256,'compact/independent.json':u['independent_sha256'],'compact/union.bin':u['union_sha256'],'compact/ranks.bin':u['ranks_sha256'],'ancestry-audit.json':a.ancestry_sha256,'parent-index.json':a.index_sha256}
 report=dict(schema='d2-complete-compact-availability-v1',status='PASS',complete_projective_unit_sector=True,n=n,k=k,range_count=len(ids),parent_count=ix['parent_count'],projective_orbits=u['unique'],projective_mass=u['projective_mass'],intrinsic_counts=u['intrinsic_counts'],files=expected,publisher_sha256=sha(Path(__file__).resolve()),representative_rule=u['identity']['representative_rule'],scope='Complete source-bound projective unit-check physical sector; output normalization and Pareto classification remain separate.')
 if a.output.exists():
  receipt=json.loads((a.output/'availability.json').read_bytes())
  if receipt!=report:raise ValueError('Existing stable publication differs')
  for name,h in expected.items():pin(a.output/name,h)
  print(json.dumps(dict(status='PASS',reused=True,availability_sha256=sha(a.output/'availability.json'))));return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=Path(tempfile.mkdtemp(prefix='.'+a.output.name+'-',dir=a.output.parent))
 def copy(source,target):
  try:os.link(source,target)
  except OSError:shutil.copyfile(source,target)
 try:
  shutil.copytree(a.union,temporary/'compact',copy_function=copy);copy(a.ancestry,temporary/'ancestry-audit.json');copy(a.index,temporary/'parent-index.json')
  for name,h in expected.items():pin(temporary/name,h)
  (temporary/'availability.json').write_text(json.dumps(report,indent=2)+'\n');temporary.rename(a.output);print(json.dumps(dict(status='PASS',availability_sha256=sha(a.output/'availability.json'),unique=u['unique'])))
 finally:
  if temporary.exists():shutil.rmtree(temporary)
if __name__=='__main__':main()
