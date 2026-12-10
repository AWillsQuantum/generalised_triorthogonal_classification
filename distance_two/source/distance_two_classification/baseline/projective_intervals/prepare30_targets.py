"""Derive bounded rank2 physical-target subsets without changing authoritative tasks."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 dest=HERE/'domain30-targets';assert not dest.exists();dest.mkdir()
 auditpath=D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json';audit=json.loads(auditpath.read_bytes());assert audit['passed']
 groups=[];parents={}
 for name in ('engaging_rank2','perlmutter_rank2'):
  path=HERE/'domain30'/f'{name}.json';assert sha(path)==audit['input_sha256'][str(path.relative_to(D2))]
  parents[str(path.relative_to(D2))]=sha(path);groups.extend(json.loads(path.read_bytes())['groups'])
 assert len(groups)==16 and len({g['check_space_id'] for g in groups})==16
 outputs={}
 for cap in (6,8):
  subset=[dict(g,tasks=[t for t in g['tasks'] if t['k']<=cap]) for g in groups]
  assert all(g['tasks'] and max(t['k'] for t in g['tasks'])==cap for g in subset)
  record=dict(schema='d2-projective-interval-lane-v1',length=30,domain_sha256=audit['domain_sha256'],index_manifest_sha256=audit['index_manifest_sha256'],proof_manifest_sha256=audit['proof_manifest_sha256'],groups=subset)
  path=dest/f'k{cap}.json';path.write_bytes(encode(record))
  outputs[str(cap)]=dict(file=path.name,sha256=sha(path),groups=16,tasks=sum(len(g['tasks']) for g in subset),indices=[t['index'] for g in subset for t in g['tasks']])
 report=dict(schema='d2-projective-rank2-target-subsets-v1',passed=True,length=30,rank=2,parent_lane_sha256=parents,parent_union_audit_sha256=sha(auditpath),source_sha256=sha(Path(__file__)),targets=outputs,scope='Exact retained rank2 tasks at physical k<=6 and k<=8 only. The target sets overlap deliberately; higher tasks remain unresolved. Every native run is target-specific and no pruned prefix is reused as a full isotropic parent ledger.')
 (dest/'publication.json').write_bytes(encode(report));print({k:{x:v for x,v in d.items() if x!='indices'} for k,d in outputs.items()})
 control=HERE/'control-targets';control.mkdir(exist_ok=True);record=json.loads((dest/'k6.json').read_bytes());record['groups']=record['groups'][:1];(control/'k6-one.json').write_bytes(encode(record))
if __name__=='__main__':main()
