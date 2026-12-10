"""Physical replay and coherently changed provenance controls for extraction."""
import hashlib, json, pathlib, shutil, subprocess, sys
H = pathlib.Path(__file__).resolve().parent
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p, v): p.write_text(json.dumps(v, sort_keys=True, separators=(',', ':')) + '\n')
def main():
    out = H / 'witness-extraction-controls'
    out.mkdir(exist_ok=False)
    groups = H / 'collect-pipeline-final/real30/groups.json'
    plan = H / 'pilot-plan.json'
    campaign = H / 'collect-real30-control'
    source = H.parents[1] / 'baseline/projective_compact/pilot-q11-1024/logical-u32be.bin'
    def command(dest, groups=groups, plan=plan, campaign=campaign, source=source, index='0'):
        return [sys.executable, '-B', str(H / 'extract_witness.py'), '--groups', str(groups),
            '--groups-sha256', sha(groups), '--plan', str(plan), '--plan-sha256', sha(plan),
            '--campaign', str(campaign), '--input', str(source), '--output', str(dest), '--class-index', index]
    cmd = command(out / 'witnesses.json')
    for i in (1, 7, 63, 127, 128, 255, 511, 767, 1000, 1023):
        cmd += ['--class-index', str(i)]
    subprocess.run(cmd, check=True, capture_output=True)
    a = json.loads((out / 'witnesses.json').read_bytes())
    assert a['status'] == 'PASS' and not a['complete_physical_domain'] and len(a['records']) == 11
    # Direct GF(2) dot products and a separate set-of-spans calculation replay
    # exact schedule widths and the published transformed tensor coefficients.
    for row in a['records']:
        full = row['check_rows'] + row['logical_rows']
        span = {0}
        for x in full: span |= {v ^ x for v in list(span)}
        assert len(span) == 4096 and all(x.bit_count() % 2 == 0 for x in span)
        labels = [tuple((x >> j) & 1 for x in full) for j in range(30)]
        assert len(set(labels)) == 30
        assert row['distance_two_coefficient'] == sum(labels[i] != labels[j] for i in range(30) for j in range(i)) == 435
        columns = [sum(v << i for i, v in enumerate(c)) for c in labels]
        s = {0}; widths = []
        for col in columns:
            s |= {v ^ col for v in list(s)}
            widths.append(len(s).bit_length() - 1)
        assert widths == row['inclusive_cut_widths'] and max(widths) == 12
        logical = row['logical_rows']
        transformed = [sum(1 << j for j in range(30) if sum((logical[i] >> j) & 1 for i in range(11) if b >> i & 1) % 2) for b in row['intrinsic_basis']]
        assert transformed == row['canonical_logical_rows']
    rejected = []
    def reject(name, cmd):
        r = subprocess.run(cmd, capture_output=True, timeout=15)
        assert r.returncode != 0, name
        rejected.append(name)
    reject('out-of-range-class', command(out / 'bad-index.json', index='1024'))
    wrong = out / 'wrong-physical.bin'; data = bytearray(source.read_bytes()); data[0] ^= 1; wrong.write_bytes(data)
    reject('physical-byte-change', command(out / 'bad-physical.json', source=wrong))
    clone = out / 'groups'; shutil.copytree(groups.parent, clone)
    gp = clone / 'groups.json'; g = json.loads(gp.read_bytes()); bp = clone / g['bounded_records']['path']
    data = bytearray(bp.read_bytes()); data[31] ^= 1; bp.write_bytes(data); g['bounded_records']['sha256'] = sha(bp); put(gp, g)
    reject('coherently-rebound-key', command(out / 'bad-key.json', groups=gp))
    cloned = out / 'campaign'; shutil.copytree(campaign, cloned)
    rp = cloned / 'chunks/000000000.json'; r = json.loads(rp.read_bytes()); r['independent_replay']['bounded'] -= 1; put(rp, r)
    # The first sorted class need not belong to the first interval: select one
    # of its representatives explicitly from the trusted stream.
    original = json.loads(groups.read_bytes()); b = (groups.parent / original['bounded_records']['path']).read_bytes()
    ci = next(i for i in range(1024) if int.from_bytes(b[40*i+32:40*i+40], 'big') < 128)
    reject('normalization-receipt-change', command(out / 'bad-receipt.json', campaign=cloned, index=str(ci)))
    gp2 = out / 'wrong-scope.json'; g = json.loads(groups.read_bytes()); g['complete_physical_domain'] = True; put(gp2, g)
    reject('coherent-cohort-upgrade', command(out / 'bad-scope.json', groups=gp2))
    result = dict(status='PASS', schema='d2-unit11-witness-extraction-controls-v1',
        explicit_witnesses=11, independent_span_and_basis_replays=11,
        rejected=rejected, witness_sha256=sha(out / 'witnesses.json'),
        sources={name:sha(H / name) for name in ('extract_witness.py', 'codec.py', 'test_extract_witness.py')})
    put(out / 'audit.json', result); print(json.dumps(result))
if __name__ == '__main__': main()
