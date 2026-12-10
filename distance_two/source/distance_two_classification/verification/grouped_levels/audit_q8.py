"""Independent replay of the real compact unit26/q8 evidence, without producer imports."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import zipfile

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
REPO=D2.parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


def main():
    started=time.monotonic()
    tensor=module('independent_tensor',D2/'verification/spanning_tensor_independent/audit.py')
    physical=module('independent_physical',D2/'verification/audit_through25.py')
    base=D2/'baseline/grouped_levels';source=json.loads((base/'source-manifest.json').read_text())
    for name,h in source['files'].items():assert sha(REPO/name)==h
    campaign=base/'validation-q8-final';receipt_path=campaign/'task-000299-orbits.json'
    receipt=json.loads(receipt_path.read_text());evidence=receipt['grouping_evidence']
    archive_path=campaign/evidence['archive_path'];assert sha(archive_path)==evidence['archive_sha256']
    with zipfile.ZipFile(archive_path) as archive:
        files={name:archive.read(name) for name in archive.namelist()}
    manifest=json.loads(files['manifest.json']);proof=json.loads(files['grouping.json'])
    for name,h in manifest['members'].items():assert hashlib.sha256(files[name]).hexdigest()==h
    raw_path=campaign/evidence['raw_level_path'];assert sha(raw_path)==receipt['worker_stdout_sha256']==proof['level_sha256']
    records=[json.loads(line) for line in raw_path.read_text().splitlines()]
    assert records.pop()==receipt['census']
    anchors={a['index']:a for a in proof['anchors']}
    resolved={a['index']:a for a in map(json.loads,files['anchors.jsonl'].splitlines())}
    assert set(anchors)==set(resolved)
    witnesses=proof['anchor_and_basis_in_physical_logicals']
    assert len(records)==len(witnesses)==len(receipt['candidates'])==7709
    for i,(raw,(anchor,basis),candidate) in enumerate(zip(records,witnesses,receipt['candidates'],strict=True)):
        assert 0<=anchor<=i and witnesses[anchor][0]==anchor
        descriptor=anchors[anchor]
        tensor.verify(raw['logical_rows'],dict(grouped=True,q=descriptor['intrinsic_k'],key=descriptor['words'],basis_in_logical_rows=basis))
        for key,value in raw.items():
            if key!='kind':assert candidate[key]==value
        for key,value in resolved[anchor]['result'].items():assert candidate[key]==value
        physical.verify_matrix(candidate)
        assert raw['check_rows']==[(1<<26)-1]
        # Independent last-cut lower bound gives exact optimality for unit H.
        assert candidate['w']==candidate['N']==candidate['k']+1
    assert sum(r['orbit_size'] for r in records)==receipt['census']['weighted_nonzero']
    result=dict(status='PASS',source_manifest_sha256=sha(base/'source-manifest.json'),source_files_verified=len(source['files']),
                candidates=7709,anchors=len(anchors),all_explicit_quotient_bases_replayed=True,
                all_physical_matrices_and_literal_schedules_verified=True,all_unit_widths_independently_optimal=True,
                receipt_sha256=sha(receipt_path),archive_sha256=sha(archive_path),
                scientific_helpers={str(p):sha(p) for p in [D2/'verification/spanning_tensor_independent/audit.py',D2/'verification/audit_through25.py']},
                auditor_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-started)
    (HERE/'audit-q8.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
