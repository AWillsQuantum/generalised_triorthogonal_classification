"""Real n16 ancestry equivalence and fail-closed parallel adapter controls."""
import argparse,copy,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parent/'projective_distributed'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(p):return json.loads(p.read_bytes())
def change(cmd,key,value):cmd[cmd.index(key)+1]=str(value)
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--worker',type=Path,default=HERE/'build/audit');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);calls=[];rejected=[]
 def run(cmd,expected=True):
  env=dict(os.environ);env.pop('SLURM_CPUS_PER_TASK',None)
  result=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=60,env=env)
  calls.append(dict(command=list(map(str,cmd)),returncode=result.returncode,stdout=result.stdout[-1000:],stderr=result.stderr[-1500:]))
  if(result.returncode==0)!=expected:raise AssertionError(calls[-1])
  return result
 def translated(cmd,name,threads=1):
  cmd=list(map(str,cmd));cmd[2]=str(HERE/'replay_union.py');change(cmd,'--output',a.output/name);change(cmd,'--scratch',a.output/'scratch');change(cmd,'--audit-worker',a.worker);change(cmd,'--audit-build-sha256',sha(a.worker.with_suffix('.build.json')));return cmd+['--threads',str(threads)]
 reference=ORIGINAL/'validation-source/n16-v2/union-audit.json'
 fullcmd=read(ORIGINAL/'validation-source/n16-v2/commands.json')[-1]
 expected=read(reference)
 def science(row):return{k:v for k,v in row.items()if k not in('sources','independent_checker','parallel_execution','seconds')}
 for threads in(1,4):
  cmd=translated(fullcmd,f'full-{threads}.json',threads);run(cmd);actual=read(a.output/f'full-{threads}.json');assert science(actual)==science(expected)
 partialcmd=read(ORIGINAL/'wrapper-validation-v1/audit.json')['calls'][1]['command'];partial=translated(partialcmd,'partial.json',4);run(partial)
 assert science(read(a.output/'partial.json'))==science(read(ORIGINAL/'wrapper-validation-v1/partial-ancestry.json'))
 def reject(name,cmd):
  change(cmd,'--output',a.output/(name+'.json'));run(cmd,False);assert not(a.output/(name+'.json')).exists();rejected.append(name)
 reject('false-complete',partial+['--complete'])
 cmd=translated(fullcmd,'unused.json');change(cmd,'--audit-build-sha256','0'*64);reject('wrong-build-pin',cmd)
 cmd=translated(fullcmd,'unused.json');oldworker=ORIGINAL/'build-final/audit';change(cmd,'--audit-worker',oldworker);change(cmd,'--audit-build-sha256',sha(oldworker.with_suffix('.build.json')));reject('serial-worker-substitution',cmd)
 cmd=translated(fullcmd,'unused.json');change(cmd,'--threads',65);reject('threads-outside-bounds',cmd)
 inputs_path=Path(fullcmd[fullcmd.index('--inputs')+1]);inputs=read(inputs_path)
 for name,mutate in [('unknown-child-source',lambda c:c['sources'].update({'replay_leaf.py':'0'*64})),('changed-child-range',lambda c:c.update(range_ids=[]))]:
  items=copy.deepcopy(inputs);cert=a.output/(name+'-certificate.json');c=read(Path(items[0]['certificate']));mutate(c);cert.write_bytes(packed(c));items[0].update(certificate=str(cert),certificate_sha256=sha(cert));authority=a.output/(name+'-inputs.json');authority.write_bytes(packed(items));cmd=translated(fullcmd,'unused.json');change(cmd,'--inputs',authority);change(cmd,'--inputs-sha256',sha(authority));reject(name,cmd)
 for filename in('replay_leaf.py','replay_union.py'):
  isolated=a.output/('original-tamper-'+filename.replace('.','-'));par=isolated/'projective_parallel';orig=isolated/'projective_distributed';par.mkdir(parents=True);orig.mkdir();shutil.copy2(HERE/'replay_union.py',par/'replay_union.py')
  for n in('replay_leaf.py','replay_union.py'):shutil.copy2(ORIGINAL/n,orig/n)
  with(orig/filename).open('a')as f:f.write('\n# coherent imported source substitution\n')
  result=run([sys.executable,'-B',par/'replay_union.py','--help'],False);assert 'frozen evidence changed'in result.stderr;rejected.append('changed-original-'+filename)
 # A coherent producer rebind cannot hide changed canonical bytes from set replay.
 original_union=Path(fullcmd[fullcmd.index('--union')+1]);corrupt=a.output/'corrupt-union';shutil.copytree(original_union,corrupt);binary=corrupt/'union.bin';data=bytearray(binary.read_bytes());data[-1]^=1;binary.write_bytes(data);m=read(corrupt/'manifest.json');m['union_sha256']=sha(binary);(corrupt/'manifest.json').write_bytes(packed(m));cmd=translated(fullcmd,'unused.json');change(cmd,'--union',corrupt);change(cmd,'--union-sha256',sha(corrupt/'manifest.json'));reject('coherent-changed-union',cmd)
 # Recursively certified serial and parallel child unions use different source namespaces.
 nested=[]
 for tag,certificate in [('serial',reference),('parallel',a.output/'full-4.json')]:
  dest=a.output/('nested-'+tag);dest.mkdir();shutil.copy2(original_union/'union.bin',dest/'union.bin');shutil.copy2(original_union/'ranks.bin',dest/'ranks.bin');m=read(original_union/'manifest.json');m['contract']['children']=[dict(manifest_sha256=sha(original_union/'manifest.json'),union_sha256=m['union_sha256'],range_ids=m['range_ids'])];(dest/'manifest.json').write_bytes(packed(m));ip=dest/'inputs.json';ip.write_bytes(packed([dict(manifest=str(original_union/'manifest.json'),manifest_sha256=sha(original_union/'manifest.json'),certificate=str(certificate),certificate_sha256=sha(certificate))]));cmd=translated(fullcmd,'nested-'+tag+'.json',4);change(cmd,'--union',dest);change(cmd,'--union-sha256',sha(dest/'manifest.json'));change(cmd,'--inputs',ip);change(cmd,'--inputs-sha256',sha(ip));run(cmd);r=read(a.output/('nested-'+tag+'.json'));assert all(r[k]==expected[k]for k in('unique','range_ids','projective_mass','intrinsic_counts','ranks_sha256','original_occurrences','complete_projective_unit_sector'));nested.append(tag)
 result=dict(schema='d2-projective-parallel-replay-controls-v1',status='PASS',real_n16_complete_records=expected['unique'],real_n16_complete_ranges=expected['range_ids'],threads=[1,4],science_exactly_original=True,partial_scope_preserved=True,recursive_union_namespaces=nested,rejected=rejected,calls=calls,sources={str(p.relative_to(HERE.parent)):sha(p)for p in(HERE/'replay_union.py',HERE/'build.py',HERE/'ordered_physical.hpp',Path(__file__),ORIGINAL/'replay_leaf.py',ORIGINAL/'replay_union.py')},parallel_build_sha256=sha(a.worker.with_suffix('.build.json')),original_reference_sha256=sha(reference))
 (a.output/'audit.json').write_bytes(packed(result));print(json.dumps({k:v for k,v in result.items()if k not in('calls','sources')}))
if __name__=='__main__':main()
