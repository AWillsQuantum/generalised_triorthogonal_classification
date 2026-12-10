"""Retire only old n30/k13 solves after pinned complete replacement coverage."""
import datetime,hashlib,json,pathlib,shlex,subprocess
D=pathlib.Path(__file__).resolve().parents[2];H=pathlib.Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();read=lambda p:json.loads(p.read_bytes())
base=read(H/'full13-normalization-audit/audit.json');extension=read(H/'cap2048-normalization-audit/audit.json');assert base['passed'] and extension['passed']
imported=read(H/'legacy-anchor-import-final/audit.json');assert imported['passed'];anchorfile=H/'legacy-anchor-import-final/q13-anchors.jsonl';assert sha(anchorfile)==imported['levels']['13']['file_sha256'];anchors={v['index']for v in map(json.loads,anchorfile.open())}
remaining={x['index'] for x in read(H/'cap2048-normalization-audit/fallbacks.json') if x['kind']=='physical'}
replacement=D/'staging/unit30-legacy13-9d479ed48b4c7c04/fallback13-targets.json';targets={v['index']for v in read(replacement)['records']};assert len(remaining)==44 and len(targets)==36 and remaining<=targets|anchors
ssh=['ssh','-S',str(pathlib.Path.home()/'.ssh/engaging-a_wills.sock'),'-o','BatchMode=yes','-o','ProxyCommand=false','a_wills@orcd-login.mit.edu']
def run(args):return subprocess.check_output(ssh+[shlex.join(args)],text=True)
before=run(['squeue','-h','-u','a_wills','-o','%i|%j|%T|%M|%C|%R']);ids=[];registrations={}
for row in before.splitlines():
 fields=row.split('|')
 if not fields[1].startswith('d2-gu30q13-'):continue
 i=int(fields[0]);p=D/f'cluster/submission-engaging-{i}.json';j=read(p)
 assert j['snapshot']=='unit-grouped-97c971f6d2dc0ee2' and j['command'][-6:-4]==['30','13']
 ids.append(i);registrations[str(i)]={'registration_sha256':sha(p),'registration':j,'queue_before':row}
assert set(ids)<=set([32358647,32358444,32358446,32358493,32358495,32358496,32358633,32358635,32358636,32358637,32358639,32358641,32358642,32358643,32358644,32358645,32358646])
if ids:run(['scancel',*map(str,ids)])
out=D/'cluster/n30-q13-grouped-retired-20261209.json';assert not out.exists();out.write_text(json.dumps(dict(schema='d2-redundant-n30-q13-retirement-v1',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),cancel_requested=ids,registrations=registrations,queue_before=before,queue_after=run(['squeue','-h','-u','a_wills','-o','%i|%j|%T|%M|%C|%R']),files_preserved=True,global_normalization_base_sha256=sha(H/'full13-normalization-audit/audit.json'),extension_audit_sha256=sha(H/'cap2048-normalization-audit/audit.json'),import_audit_sha256=sha(H/'legacy-anchor-import-final/audit.json'),legacy_remaining44=sorted(remaining),already_completed=sorted(remaining&anchors),replacement_targets_sha256=sha(replacement),replacement_registration_sha256=sha(H/'unit30-legacy13-9d479ed48b4c7c04-step.json'),source_sha256=sha(pathlib.Path(__file__))),indent=2)+'\n');print(ids)
