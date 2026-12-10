"""Orchestration boundaries only; no synthetic complete scientific certificate."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('finish_union',H/'finish_union.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
with tempfile.TemporaryDirectory(dir=H)as tmp:
 root=Path(tmp);folder=root/'attempt'
 assert M.attempt_action(folder)=='produce';checks.append('missing attempt starts producer')
 folder.mkdir();(folder/'frontier.jsonl.gz').write_bytes(b'incomplete')
 assert M.attempt_action(folder)=='preserve_and_restart';checks.append('partial gzip and no seal restart separately')
 pub=folder/'publication.json';pub.write_bytes(b'{"schema":')
 assert M.attempt_action(folder)=='preserve_and_restart';checks.append('truncated producer seal is preserved')
 pub.write_bytes((M.D/'results/frontier30-partial-union/publication.json').read_bytes())
 try:M.attempt_action(folder)
 except AssertionError:checks.append('actual 3.12m-row partial publication rejected as complete')
 else:raise AssertionError('partial accepted')
 # A routing-only mock exercises the completed-producer branch; it is never
 # passed to an auditor, installed, or labelled a scientific certificate.
 pub.write_text(json.dumps(dict(schema='d2-through30-four-sector-publication-v1',status='PASS',complete_within_scope=True)))
 assert M.attempt_action(folder)=='audit';checks.append('producer seal selects independent audit; no final claim')
 M.save(root/'state.json',dict(phase='produced',attempt=0));before=(root/'state.json').read_bytes()
 M.save(root/'state.json',dict(phase='auditing',attempt=0));assert M.read(root/'state.json')['phase']=='auditing' and before!=(root/'state.json').read_bytes();checks.append('atomic phase checkpoint replacement')
 assert not list(root.glob('.state.json*'));checks.append('atomic temporary state removed')
 plan,missing=M.make_plan();assert plan is None and set(missing)<=set(M.REQUIRED) and missing;checks.append('actual unfinished q10/q11 cannot create final plan')
report=dict(schema='d2-final-union-watcher-orchestration-controls-v1',status='PASS',scope='State/absence/partial boundaries only; original complete-science checks remain in the unchanged producer and auditor.',checks=checks,source_sha256={str(p.relative_to(M.D)):sha(p)for p in[H/'finish_union.py',Path(__file__)]},partial_control_sha256=sha(M.D/'results/frontier30-partial-union/publication.json'))
p=H/'final-union-watcher-controls.json';assert not p.exists();p.write_text(json.dumps(report,indent=2)+'\n');print(sha(p))
