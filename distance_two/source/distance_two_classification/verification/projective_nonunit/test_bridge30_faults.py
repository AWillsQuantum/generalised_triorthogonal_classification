"""Isolated hostile-cache and replay tests for the audited n30 bridge adapter."""
import hashlib,importlib.util,json,shutil,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
D2=Path(__file__).resolve().parents[2];source=D2/'baseline/projective_intervals/resolve30_bridge.py'
spec=importlib.util.spec_from_file_location('n30bridge',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
original=D2/'results/laptop/projective30-r5plus-bridge-final';audit=D2/'verification/projective_nonunit/n30-wide-physical-audit.json'
out=Path(tempfile.mkdtemp(prefix='bridge30-faults-',dir=Path(__file__).parent))
a=SimpleNamespace(lane=D2/'baseline/projective_intervals/domain30-wide/laptop.json',audit=audit,audit_sha256=module.sha(audit),output=out,tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31',maximum_intrinsic=8,reference=D2/'results/laptop/projective30-r5plus-resolved')
work,_,_=module.inventory(a);resolver=module.Resolver(a);tests={}
def reject(name,action):
 try:action()
 except (AssertionError,ValueError):tests[name]='PASS'
 else:raise AssertionError(name+' was accepted')
def read(p):return json.loads(p.read_bytes())
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(module.packed(v))
# A caller pin is required even when an audit is internally self-consistent.
valid=a.audit_sha256;a.audit_sha256='0'*64;reject('wrong_audit_pin',lambda:module.inventory(a));a.audit_sha256=valid
positive=next(item for item in work if len(item[1].read_bytes().splitlines())>1)
task,path,proof,digest,pin=positive;idx=task['index'];rows=[json.loads(line) for line in path.open()][:-1]
member=read(original/'members'/f'task-{idx:08}.json');damaged=json.loads(json.dumps(member));damaged['members'][0][1][0]=0
write(out/'members'/f'task-{idx:08}.json',damaged);reject('invalid_member_basis',lambda:resolver.level(positive))
write(out/'members'/f'task-{idx:08}.json',member)
# A matching raw filename is insufficient without the original content hash.
rawcopy=out/'tampered-raw.jsonl';rawcopy.write_bytes(path.read_bytes()+b' ')
reject('changed_raw_bytes',lambda:resolver.level((task,rawcopy,proof,digest,pin)))
tag,basis=member['members'][0];anchor=read(original/'anchors'/tag/'anchor.json');assert anchor['kind']=='verified-registry'
damaged=json.loads(json.dumps(anchor));damaged['result']['output_words'][0]^=1
write(out/'anchors'/tag/'anchor.json',damaged)
source_info=dict(raw_path=str(path.relative_to(D2)),raw_sha256=digest,capture_proof=str((path.parent/'complete.json').relative_to(D2)),capture_proof_sha256=module.sha(path.parent/'complete.json'),candidate_index=0)
reject('changed_registry_result',lambda:resolver.anchor(tag,basis,rows[0],module.binding(proof,digest),source_info))
write(out/'anchors'/tag/'anchor.json',anchor)
# Direct legacy anchors are also tied to an independently replayed physical basis.
directpath=next(p for p in original.glob('anchors/*/anchor.json') if read(p)['kind']=='direct-legacy-canonicalization')
direct=read(directpath);dest=out/'anchors'/direct['tag'];shutil.copytree(directpath.parent,dest,dirs_exist_ok=True)
damaged=json.loads(json.dumps(direct));damaged['basis'][0]=0;write(dest/'anchor.json',damaged)
reject('changed_direct_anchor_basis',lambda:resolver.anchor(direct['tag'],direct['basis'],direct['raw'],direct['raw_binding'],direct['source']))
write(dest/'anchor.json',direct)
# Finish a normal task, then replay it without modifying any complete evidence.
resolver.level(positive)
tracked=[p for p in out.rglob('*.json') if p.name!='tampered-raw.jsonl'];before={str(p):(module.sha(p),p.stat().st_mtime_ns) for p in tracked}
resolver.memo={};resolver.level(positive)
assert before=={str(p):(module.sha(p),p.stat().st_mtime_ns) for p in tracked};tests['complete_receipt_replay_preserves_bytes_and_mtime']='PASS'
result=dict(schema='d2-projective-n30-bridge-fault-tests-v1',status='PASS',source_sha256=module.sha(source),test_source_sha256=module.sha(Path(__file__)),tests=tests,reference_publication_sha256=module.sha(original/'publication-c7c0b52fb731df47.json'),isolated_directory=str(out.relative_to(D2)))
target=Path(__file__).with_name('bridge30-fault-tests.json');assert not target.exists();write(target,result);print(result)
