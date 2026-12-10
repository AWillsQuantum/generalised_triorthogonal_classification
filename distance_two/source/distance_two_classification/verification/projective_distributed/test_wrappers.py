"""Full/partial scope and coherent-tamper controls for distributed certificates."""
import argparse,copy,hashlib,json,shutil,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];BASE=ROOT/'baseline/projective_compact_distributed'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);calls=[]
 def call(cmd,success=True):
  r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=60);calls.append(dict(command=list(map(str,cmd)),returncode=r.returncode,stdout=r.stdout[-1000:],stderr=r.stderr[-1500:]))
  if(r.returncode==0)!=success:raise AssertionError(calls[-1])
 def setarg(cmd,key,value):cmd[cmd.index(key)+1]=str(value)
 control=BASE/'validation/n16-complete-v2';leaf=control/'published/leaf-c14196f132c1e9be0508/manifest.json';authority=a.output/'authority.json';index=ROOT/'baseline/projective_compressed/validation/final-v1/index.json';authority.write_bytes(packed(dict(index_sha256=sha(index),range_ids=[0])))
 command=json.loads((control/'audit.json').read_bytes())['command'];command=command[:command.index('--children')];command[5]=str(a.output/'partial-union');command+=['--children',str(leaf),'--children-sha256',sha(leaf),'--authority',str(authority),'--authority-sha256',sha(authority)];call(command)
 union=next(x for x in(a.output/'partial-union').glob('union-*')if x.is_dir());source_cert=HERE/'validation-source/n16-v2/leaf-002.json';inputs=a.output/'inputs.json';inputs.write_bytes(packed([dict(manifest=str(leaf),manifest_sha256=sha(leaf),certificate=str(source_cert),certificate_sha256=sha(source_cert))]));audit_worker=HERE/'build-final/audit';ancestry=a.output/'partial-ancestry.json'
 args=dict(index=index,union=union,inputs=inputs,**{'audit-worker':audit_worker,'scratch':a.output/'temporary','output':ancestry});command=[sys.executable,'-B',HERE/'replay_union.py']
 for key,value in args.items():command+=['--'+key,value]
 for key,value in dict(index=sha(index),union=sha(union/'manifest.json'),inputs=sha(inputs),**{'audit-build':sha(audit_worker.with_suffix('.build.json'))}).items():command+=['--'+key+'-sha256',value]
 call(command);bad=list(command);bad+=['--complete'];setarg(bad,'--output',a.output/'false-complete.json');call(bad,False)
 exporter=BASE/'build-export/export';partial=a.output/'fixed-partial';command=[sys.executable,'-B',BASE/'publish_fixed.py','--partial']
 for key,value in dict(index=index,union=union,ancestry=ancestry,worker=exporter,output=partial).items():command+=['--'+key,value]
 for key,value in dict(index=sha(index),union=sha(union/'manifest.json'),ancestry=sha(ancestry),build=sha(exporter.with_suffix('.build.json'))).items():command+=['--'+key+'-sha256',value]
 call(command);proof=partial/'q06-fixed.proof.json';verify=[sys.executable,'-B',HERE/'verify_fixed.py',proof,'--proof-sha256',sha(proof),'--ancestry-sha256',sha(ancestry),'--output',a.output/'partial-fixed-audit.json']
 call(verify,False);call([*verify,'--allow-partial']);valid=json.loads(proof.read_bytes());assert valid['projective_mass']==json.loads(index.read_bytes())['expected_child_projective_mass']and not valid['complete_projective_unit_sector']
 full=BASE/'validation/n16-fixed-v1';tests=[]
 def fault(name,mutate):
  target=a.output/name;shutil.copytree(full,target);path=target/'q06-fixed.proof.json';p=json.loads(path.read_bytes());mutate(target,p);path.write_bytes(packed(p));cmd=[sys.executable,'-B',HERE/'verify_fixed.py',path,'--proof-sha256',sha(path),'--ancestry-sha256',p['ancestry']['sha256'],'--output',a.output/(name+'-audit.json')];call(cmd,False);tests.append(name)
 def logical_changed(folder,p):
  path=folder/p['logical_records']['file'];body=bytearray(path.read_bytes());body[3]^=1;path.write_bytes(body);p['logical_records']['sha256']=sha(path)
 fault('logical-coherently-rehashed',logical_changed)
 def rank_changed(folder,p):
  path=folder/p['rank_records']['file'];body=bytearray(path.read_bytes());body[0]^=1;path.write_bytes(body);p['rank_records']['sha256']=sha(path)
 fault('rank-coherently-rehashed',rank_changed)
 def canonical_changed(folder,p):
  path=folder/p['canonical_records']['file'];body=bytearray(path.read_bytes());body[15]^=1;path.write_bytes(body);p['canonical_records']['sha256']=sha(path)
 fault('canonical-coherently-rehashed',canonical_changed)
 fault('false-partial-scope',lambda folder,p:p.update(schema='d2-projective-distributed-fixed-cohort-v1',complete_projective_unit_sector=False,expected_projective_mass=None))
 fault('coverage-gap',lambda folder,p:p['coverage'].update(range_ids=[0,1],range_count=2))
 fault('wrong-mass',lambda folder,p:p.update(projective_mass=p['projective_mass']+1))
 fault('wrong-parent',lambda folder,p:p.update(parent_proof_sha256='0'*64))
 fault('wrong-record-size',lambda folder,p:p['logical_records'].update(bytes_per_record=20))
 # A genuinely corrupted original zstd fixture must fail original source replay.
 source_cmd=json.loads((HERE/'validation-source/n16-v2/commands.json').read_bytes())[2];setarg(source_cmd,'--campaign',ROOT/'baseline/projective_compressed/validation/final-v1/compressed');setarg(source_cmd,'--output',a.output/'corrupt-original.json');call(source_cmd,False);tests.append('corrupted-original-native')
 result=dict(schema='d2-distributed-wrapper-controls-v1',status='PASS',full_records=2,partial_records=2,partial_ranges=[0],partial_mass_equals_full_but_complete_false=True,hostile_cases=len(tests)+2,tests=tests,calls=calls,sources={p.name:sha(p)for p in[HERE/'replay_leaf.py',HERE/'replay_union.py',HERE/'verify_fixed.py',Path(__file__).resolve(),BASE/'export.cpp',BASE/'publish_fixed.py',BASE/'build_export.py']})
 (a.output/'audit.json').write_bytes(packed(result));print(json.dumps(dict(status='PASS',hostile_cases=result['hostile_cases'])))
if __name__=='__main__':main()
