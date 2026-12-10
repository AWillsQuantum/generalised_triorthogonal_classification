"""Combine scoped unit results and complete projective-only nonunit tasks at length 28."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline'))
from merge import add_frontier
sys.path.insert(0,str(D2/'verification'))
from audit_cutoff import verify_matrix
from audit_through25 import pareto,semantic

def read(path):return json.loads(path.read_bytes())

def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('scoped','batch','discovery','output'):p.add_argument(name,type=Path)
    a=p.parse_args();assert __debug__ and not a.output.exists()
    scoped=read(a.scoped);domain_file=D2/'baseline/tasks27-28.json';domain=read(domain_file)
    assert scoped['schema']=='d2-scoped-output-task-frontier-v1' and scoped['output_identity']['maximum_input_length']==29
    assert scoped['domain_sha256']==sha(domain_file)
    assert scoped['output_identity']['manifest_sha256']==sha(D2/'results/unit-high28-v1/identity.json')=='d2213fe11e54038d9c029d8447f60122570f26c1564d1d6c7f9846b02376eab7'
    review_file=D2/'verification/projective_nonunit/independent-source-review-final.json';review=read(review_file)
    assert review['status']=='PASS'
    snapshot=D2/'staging'/review['snapshot']
    assert sha(snapshot/'manifest.sha256')==review['snapshot_manifest_sha256']
    for line in (snapshot/'manifest.sha256').read_text().splitlines():
        digest,name=line.split();assert sha(snapshot/name)==digest
    batch_file=a.batch/'publication.json';release=read(batch_file)
    assert release['schema']=='d2-resolved-projective-nonunit-batch-v1' and release['domain_sha256']==scoped['domain_sha256']
    raw=D2/release['raw_root'];exe=HERE/'build-reviewed/raw-nonunit';tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    lane=snapshot/'laptop.json'
    assert release['lane_sha256']==sha(lane) and sha(exe)==release['raw_binary_sha256']==review['reviewed_binary_sha256']
    subprocess.run([sys.executable,'-B',str(HERE/'resolve.py'),str(domain_file),str(lane),str(raw),
                    str(a.batch),str(exe),str(tensor),'--check-ranks',*map(str,release['check_ranks']),'--verify-only'],check=True)
    full_missing=set(scoped['coverage']['28']['missing_tasks']);newly_covered=set()
    rows=list(scoped['protocols']);positive=0
    for key,digest in release['receipts'].items():
        idx=int(key);path=a.batch/f'projective-task-{idx:06}.json';assert sha(path)==digest
        value=read(path);task=domain['tasks'][idx]
        assert value['task']==task and task['n']==28 and task['r'] in release['check_ranks']
        assert value['projective_census']['kind']=='projective_census'
        if idx not in full_missing:
            # A fresh overlay must explicitly compare any ordinary duplicate before admission.
            raise ValueError(f'Overlapping receipt {idx} requires a marked-orbit comparison')
        newly_covered.add(idx);positive+=len(value['candidates'])
        rows.extend(dict(row,source_task=idx) for row in value['candidates'])
    assert positive==release['candidates'] and len(newly_covered)==release['tasks']
    extra=read(a.discovery)
    assert extra['status']=='PASS' and extra['n']==28 and extra['k']==9
    assert extra['new_intrinsic9_classes']==len(extra['records'])
    for name,digest in extra['sources'].items():
        assert sha(D2/name)==digest,name
    for r in extra['records']:
        row=r['protocol'];assert row['n']==28 and row['r']==1 and row['k']==row['intrinsic_k']==9
        assert row['N']==row['w']==10;verify_matrix(row);rows.append(dict(row,source_task=1097))
    assert domain['tasks'][1097]['r']==1 and domain['tasks'][1097]['k']==9
    frontier={}
    for row in rows:add_frontier(frontier,row)
    survivors=sorted((r for group in frontier.values() for r in group),key=lambda r:(r['intrinsic_k'],r['output_id'],r['n'],r['N'],r['w']))
    assert pareto(rows)=={semantic(r) for r in survivors}
    missing=sorted(full_missing-newly_covered)
    result=dict(schema='d2-projective-pareto-interval-v1',exact_distance=2,maximum_input_length=28,
                domain_sha256=sha(domain_file),ordinary_and_scoped_frontier_sha256=sha(a.scoped),
                grouped_batch_sha256=sha(batch_file),review_sha256=sha(review_file),additional_witnesses_sha256=sha(a.discovery),
                projector_sha256=sha(Path(__file__)),complete_for_pareto=not missing,full_isotropic_census_claim=False,
                previously_missing=len(full_missing),newly_covered_tasks=sorted(newly_covered),newly_covered_candidates=positive,
                unresolved_tasks=[domain['tasks'][i] for i in missing],partial_unit9_discoveries=len(extra['records']),
                output_identity=scoped['output_identity'],protocols=survivors)
    a.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print('Remaining tasks:',missing,'frontier triples:',len(survivors),flush=True)

if __name__=='__main__':main()
