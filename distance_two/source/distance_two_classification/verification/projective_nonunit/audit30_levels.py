"""Audit exact completed projective levels even when the whole-H run timed out."""
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
from audit30_raw import physical
D2=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def lane_ancestry(path):
 base=D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json';audit=read(base);assert audit['passed']
 name=str(path.resolve().relative_to(D2));digest=sha(path);lane=read(path);evidence={str(base.relative_to(D2)):sha(base)}
 if name in audit['input_sha256']:assert digest==audit['input_sha256'][name]
 else:
  target_audit=D2/'verification/indexed_domain/n30-rank2-target-audit.json';independent=read(target_audit)
  planpath=D2/'baseline/projective_intervals/domain30-targets/publication.json';plan=read(planpath);assert plan['passed'] and plan['parent_union_audit_sha256']==sha(base)
  assert independent['passed'] and independent['publication_sha256']==sha(planpath) and independent['parent_union_audit_sha256']==sha(base)
  cap=next(int(k)for k,v in plan['targets'].items() if v['sha256']==digest)
  parents=[]
  for parent,h in plan['parent_lane_sha256'].items():
   assert sha(D2/parent)==h==audit['input_sha256'][parent];parents.extend(read(D2/parent)['groups'])
  expected=[dict(g,tasks=[t for t in g['tasks'] if t['k']<=cap]) for g in parents]
  assert lane['groups']==expected and len({t['index']for g in expected for t in g['tasks']})==plan['targets'][str(cap)]['tasks']
  # The independently published target audit is retained as evidence; direct
  # exact subset comparison above is the admission test, independent of its field names.
  evidence.update({str(target_audit.relative_to(D2)):sha(target_audit),str(planpath.relative_to(D2)):sha(planpath)})
 for key in ('domain_sha256','index_manifest_sha256','proof_manifest_sha256'):assert lane[key]==audit[key]
 assert lane['schema']=='d2-projective-interval-lane-v1' and lane['length']==30
 return lane,evidence

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('lane','raw','capture','binary','output'):p.add_argument(name,type=Path)
 a=p.parse_args();assert __debug__ and not a.output.exists()
 for name in ('lane','raw','capture','binary','output'):setattr(a,name,getattr(a,name).resolve())
 lane,ancestry=lane_ancestry(a.lane);assert sha(a.binary)==read(a.binary.with_suffix('.build.json'))['binary_sha256']
 tasks={};missing=[];counts=Counter();candidates=0;seen=set()
 for group in lane['groups']:
  h=group['check_space_id'];target=max(t['k']for t in group['tasks'])
  for task in group['tasks']:
   idx=task['index'];assert idx not in seen;seen.add(idx)
   raw=a.raw/h/f'q{task["k"]:02}.jsonl';rp=raw.with_suffix('.receipt.json')
   if not raw.exists()or not rp.exists():missing.append(idx);continue
   receipt=read(rp);v=receipt['inputs']
   assert receipt['schema']=='d2-projective-interval-level-v1' and receipt['k']==task['k'] and receipt['stdout_sha256']==sha(raw)
   assert all(v[k]==lane[k]for k in ('domain_sha256','index_manifest_sha256','proof_manifest_sha256'))
   assert v['lane_sha256']==sha(a.lane) and v['required_tasks']==group['tasks'] and v['target_k']==target and task['k']<=target
   assert all(v[k]==task[k]for k in ('n','r','check_rows','check_space_id')) and task['supported']
   assert v['binary_sha256']==sha(a.binary) and v['build_sha256']==sha(a.binary.with_suffix('.build.json')) and v['driver_sha256']==sha(a.capture)
   assert v['dependency_sha256']=={name:sha(a.capture.parent/name)for name in ('process_control.py','resource_runner.py')}
   rows=[json.loads(line)for line in raw.open()];census=rows.pop()
   assert census==receipt['projective_census'] and census['kind']=='projective_census' and census['mode']=='orbits' and all(census[k]==task[k]for k in ('n','r','k'))
   assert len(rows)==census['nonzero_representatives'] and sum(c['orbit_size']for c in rows)==census['weighted_nonzero']
   assert census['nonzero_representatives']<=census['projective_representatives']<=census['visited_representatives'] and census['weighted_nonzero']<=census['weighted_projective']<=census['weighted_visited_subspaces']
   for row in rows:
    assert row['kind']=='raw_candidate' and all(row[k]==task[k]for k in ('n','r','k','check_rows'));physical(row);counts[row['intrinsic_k']]+=1
   tasks[str(idx)]=dict(task=task,raw_path=str(raw.relative_to(D2)),raw_sha256=sha(raw),capture_receipt_sha256=sha(rp),target_k=target,candidates=len(rows));candidates+=len(rows)
 report=dict(schema='d2-independent-projective-n30-level-audit-v1',status='PASS',source_sha256=sha(Path(__file__)),physical_verifier_sha256=sha(Path(__file__).with_name('audit30_raw.py')),lane_sha256=sha(a.lane),lane_ancestry_sha256=ancestry,raw_root=str(a.raw),capture_sha256=sha(a.capture),binary_sha256=sha(a.binary),build_sha256=sha(a.binary.with_suffix('.build.json')),expected_tasks=len(seen),verified_retained_tasks=len(tasks),verified_candidates=candidates,missing_tasks=missing,intrinsic_distribution=dict(counts),tasks=tasks,scope='Only atomically completed individual levels are admitted. Whole-H completion and complete isotropic census are not asserted. Target-specific visited counts are retained separately.')
 a.output.write_text(json.dumps(report,separators=(',',':'))+'\n');print({k:report[k]for k in ('verified_retained_tasks','verified_candidates','expected_tasks','intrinsic_distribution')})
if __name__=='__main__':main()
