"""Replay the finite pilot's immutable native/zstd records and report estimates."""
import hashlib,json
from pathlib import Path
import zstandard

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    dep=json.loads((HERE/'q11-pilot-deployment-v2.json').read_bytes())
    plan_path=HERE/'q11-pilot-plan-v2.json';assert sha(plan_path)==dep['plan_sha256'];plan=json.loads(plan_path.read_bytes())
    root=BASE/'results/perlmutter'/dep['snapshot'];reports=list(root.glob('pilot-result-*.json'));assert len(reports)==1
    result=json.loads(reports[0].read_bytes());assert result['plan_sha256']==dep['plan_sha256'];assert result['coverage']=='selected_parent_ranges_only'
    entries={x['start']:x for x in plan['samples']};assert len(result['ranges'])==len(entries)
    for row in result['ranges']:
        entry=entries.pop(row['start']);path=root/'q11-parts'/f"{row['start']:09d}-{row['count']:05d}.jsonl";rp=path.with_suffix('.receipt.json');cp=path.with_suffix('.jsonl.zst')
        assert sha(path)==row['output_sha256']and sha(rp)==row['receipt_sha256']and sha(cp)==row['compressed_sha256']
        body=path.read_bytes();assert zstandard.ZstdDecompressor().decompress(cp.read_bytes())==body
        receipt=json.loads(rp.read_bytes());assert receipt['output_sha256']==row['output_sha256'];assert receipt['inputs']['domain']==result['domain']
        assert receipt['inputs']['payload_sha256']==entry['payload_sha256']
        footer=json.loads(body.splitlines()[-1]);assert footer==row['footer'];assert footer['input_orbits']==entry['count']and footer['input_projective_mass']==entry['mass']and footer['weighted_incidence']==entry['weighted_incidence']
        assert footer['distinct_projective_orbits']==len(body.splitlines())-1
        keys=[tuple(json.loads(line)['key'])for line in body.splitlines()[:-1]];assert all(a<b for a,b in zip(keys,keys[1:]))
    assert not entries
    rows=result['ranges'];parents=sum(x['count']for x in rows);factor=plan['parent_count']/parents
    report=dict(schema='d2-unit30-q11-pilot-resource-estimate-v1',status='PASS',scope='Stratified pilot estimates only; no completed q11 coverage',
        verifier_sha256=sha(Path(__file__).resolve()),plan_sha256=sha(plan_path),native_report_sha256=sha(reports[0]),parent_proof_sha256=plan['source']['proof_sha256'],
        slurm_step='62910019.26',slurm_elapsed_seconds=12,slurm_total_cpu_seconds=64.494,
        sampled_parents=parents,full_parent_count=plan['parent_count'],sample_native_occurrences=sum(x['footer']['distinct_projective_orbits']for x in rows),
        sample_native_bytes=sum(x['raw_bytes']for x in rows),sample_zstd_bytes=sum(x['zstd_bytes']for x in rows),
        projected_native_core_hours=64.494*factor/3600,projected_raw_bytes=sum(x['raw_bytes']for x in rows)*factor,
        projected_zstd_bytes=sum(x['zstd_bytes']for x in rows)*factor,
        maximum_range_seconds=max(x['wall_seconds']for x in rows),minimum_range_seconds=min(x['wall_seconds']for x in rows),
        caveat='Eight-parent samples do not measure production512-parent memory, cross-range global deduplication or native scalability. Use conservative headroom and a production-sized memory control.')
    with(HERE/'q11-pilot-resource-report.json').open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)
if __name__=='__main__':main()
