"""Reconstruct the intrinsic-13 output partition and cumulative Pareto table through 31."""
import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

import algebra


HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def change(rows, basis):
    out = []
    for coefficient in basis:
        row = 0
        while coefficient:
            bit = coefficient & -coefficient
            row ^= rows[bit.bit_length()-1]
            coefficient ^= bit
        out.append(row)
    return out


def physical_words(rows):
    q = len(rows)
    terms = algebra.terms(q)
    result = sum(((rows[a] & rows[b] & rows[c]).bit_count() & 1) << i
                 for i,(a,b,c) in enumerate(terms))
    return [(result >> j) & ((1 << 64)-1) for j in range(0, q + q*(q-1)//2 + q*(q-1)*(q-2)//6, 64)]


def bounded_key(words):
    return 'bounded-' + ''.join(f'{word:016x}' for word in words)


def assignments(stage, folder):
    metadata = read(HERE / stage / 'audit.json')
    assert metadata['passed'] and metadata['complete_normalization_coverage']
    outer = D2 / 'results/perlmutter' / folder
    physical, prior = {}, {}
    for name, evidence in metadata['parts_evidence'].items():
        path = outer / name / 'answers.jsonl'
        assert sha(path) == evidence['answer_sha256'] and sha(path.with_name('receipt.json')) == evidence['receipt_sha256']
        dest = prior if name.startswith('registry-') else physical
        for line in path.open():
            item = json.loads(line)
            assert item['index'] not in dest
            dest[item['index']] = item
    return physical, prior


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    assert __debug__ and not args.destination.exists()
    identity = read(args.directory / 'identity.json')
    receipt_path = args.directory / 'unit13-pareto-task.json'
    receipt = read(receipt_path)
    assert sha(receipt_path) == '2fbe92ad702bac84e7bd73acce30a9bdcad6a261bd36bb5735136fdb3f2c7ca5'
    assert sha(args.directory / 'identity.json') == receipt['identity_sha256'] == 'a1b2cdc0b5068e246ac83a692e1846724bfdaad15b37e7347310632b72ead229'
    for name, digest in receipt['evidence'].items():
        assert sha((D2.parent if name.startswith('research/') else D2) / name) == digest
    cert29 = read(D2 / 'results/through29-certification.json')
    assert cert29['complete_within_scope'] and cert29['maximum_input_length'] == 29
    previous_table = D2 / 'results/table-through29.csv'
    assert sha(previous_table) == cert29['evidence']['results/table-through29.csv']
    with previous_table.open() as stream:
        prior_rows = {r['output_id']: r for r in csv.DictReader(stream) if int(r['intrinsic_k']) == 13}
    assert len(prior_rows) == 135 and all(int(r['n'])<=28 and int(r['N'])==int(r['w'])==14 for r in prior_rows.values())
    rawpath = D2 / read(HERE / 'input13/manifest.json')['raw_path']
    ancestry = read(D2 / 'verification/projective_stream/n30-q13-audit.json')
    raw = [json.loads(line) for line in rawpath.open()]
    census = raw.pop()
    assert ancestry['status'] == 'PASS' and census == receipt['projective_census']
    assert ancestry['levels'][0]['nonzero_orbits'] == len(raw) == 45502
    assert ancestry['levels'][0]['raw_sha256'] == sha(rawpath) == receipt['raw_sha256']
    physical, registry = assignments('full13-normalization-audit', 'unit30-normalization-796d1c76d33b39c8')
    extra, extra_registry = assignments('cap2048-normalization-audit', 'unit30-normalization-f259eeded0560bd1')
    assert set(physical) == set(range(len(raw)))
    for original, ext in ((physical, extra), (registry, extra_registry)):
        assert ext.keys() == {i for i,a in original.items() if not a['normalization']['bounded']}
        original.update(ext)
    previous = {r['index']: r for r in map(json.loads,(HERE/'input13/registry-part00.jsonl').open())}
    assert registry.keys() == previous.keys() and {r['output_id'] for r in previous.values()} == set(prior_rows)
    fallback = read(HERE/'fallback13-equivalence.json')
    profile = read(HERE/'fallback13-descriptor-profile.json')
    finite = {}
    desc = D2/'verification/intrinsic_normalization/descriptor'
    for group in fallback['groups']:
        h = group['descriptor_sha256']
        members = [m['record'] for m in group['members']]
        assert profile['groups'][h] == members
        payload = ''.join(' '.join(map(str, [13,*r['words']]))+'\n' for r in members)
        output = subprocess.check_output([str(desc)], text=True, input=payload).splitlines()
        for m, report in zip(group['members'], map(json.loads,output), strict=True):
            assert report['descriptor'] == profile['descriptors'][h] and report['primal_points']>2048
            member = m['record']
            key = (member['kind'], member.get('index', member.get('output_id')))
            assert key not in finite
            finite[key] = ('finite-'+h, member['words'])
            assert algebra.image(13, member['words'], m['basis_to_reference']) == group['reference']['words']
    assert len(finite)==48 and len({json.dumps(d) for d in profile['descriptors'].values()})==len(profile['groups'])==13
    old_keys = {}
    for i,a in registry.items():
        r = previous[i]; normal = a['normalization']; oid = r['output_id']
        if normal['bounded']:
            assert algebra.image(13, r['words'],normal['basis']) == normal['words']
            key = bounded_key(normal['words'])
        else:
            key, words = finite['prior',oid]
            assert words == r['words']
        assert key not in old_keys
        old_keys[key] = oid
    expected = defaultdict(list)
    shortenings = read(HERE/'degenerate13-shortening-v2.json')['witnesses']
    omitted = set()
    for i,r in enumerate(raw):
        rows = r['logical_rows']; q=r['intrinsic_k']
        if q<13:
            omitted.add(str(i)); s=shortenings[str(i)]
            assert s['n']<=28 and s['N']==s['w']==q+1 and s['k']==q
            assert physical_words(s['logical_rows']) == physical_words([rows[j] for j in s['selected_indices']])
            continue
        assert (r['n'], r['k'], r['r'], r['d_Z'], r['check_rows']) == (30,13,1,2,[(1<<30)-1])
        a = physical[i]; normal = a['normalization']; assert normal['q']==13
        if normal['bounded']:
            quotient = a['quotient_basis_in_logical_rows']
            assert algebra.rank(quotient)==algebra.rank(normal['basis'])==13
            assert physical_words(change(change(rows,quotient), normal['basis']))==normal['words']
            key = bounded_key(normal['words'])
        else:
            key,words = finite['physical',i]
            assert physical_words(rows)==words
        expected[key].append(i)
    assert omitted==set(shortenings) and len(omitted)==192 and expected.keys()==identity['classes'].keys()
    candidates = {r['output_id']: r for r in receipt['candidates']}
    assert len(candidates)==len(receipt['candidates'])
    output = {oid:[int(r[k]) for k in ('n','N','w')] for oid,r in prior_rows.items()}
    seen = set()
    for key,indices in expected.items():
        group = identity['classes'][key]; oid = group['output_id']; rep = group['representative_index']
        assert group['physical_indices']==indices and rep in indices and oid not in seen
        seen.add(oid)
        basis = receipt['basis_witnesses'][oid]
        assert len(basis)==algebra.rank(basis)==13 and all(0<x<8192 for x in basis)
        assert physical_words(change(raw[rep]['logical_rows'],basis))==group['output_words']
        assert group['dominated_by_prior_n28'] == (key in old_keys)
        if key in old_keys:
            assert old_keys[key]==oid and oid in prior_rows and oid not in candidates
        else:
            r = candidates[oid]
            assert oid not in prior_rows and r['n']==30 and r['N']==r['w']==14
            assert r['output_words']==group['output_words'] and r['logical_rows']==raw[rep]['logical_rows']
            output[oid]=[30,14,14]
    assert seen==set(receipt['basis_witnesses']) and set(candidates)==seen-set(prior_rows)
    width_file = args.directory/'independent-physical-width.json.gz'
    width=json.loads(gzip.decompress(width_file.read_bytes()))
    assert width['status']=='PASS' and width['input_sha256']==sha(receipt_path)
    assert width['physical_witnesses']==width['exact_by_final_cut']==len(candidates)
    # At 31 inputs a full-support check rank <=3 would force even length.
    # For rank >=4, k+r <= floor(31/2) makes q=13 impossible.
    args.destination.mkdir()
    table = args.destination/'table.csv'
    with table.open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['output_id','intrinsic_k','n','N','w','d_Z'])
        for oid,costs in sorted(output.items()):writer.writerow([oid,13,*costs,2])
    evidence=[args.directory/'identity.json',receipt_path,width_file,previous_table,
              D2/'results/through29-certification.json',D2/'verification/projective_stream/n30-q13-audit.json',
              HERE/'Q13_SCOPE30.md',HERE/'fallback13-equivalence.json',HERE/'fallback13-descriptor-profile.json',
              HERE/'full13-normalization-audit/audit.json',HERE/'cap2048-normalization-audit/audit.json',
              HERE/'degenerate13-shortening-v2.json',HERE/'algebra.py',desc,Path(__file__)]
    report=dict(status='PASS',complete_within_scope=True,maximum_input_length=31,intrinsic_output_dimension=13,
                exact_distance=2,pareto_objectives=['n','N','w'],output_classes=len(output),pareto_triples=len(output),
                first_at_30=len(candidates),physical_orbits=len(raw),degenerate_strictly_shortened=len(omitted),
                physical_classes_at_30=len(seen),earlier_classes_at_30=len(seen&set(prior_rows)),
                finite_new_ids=sum(oid.startswith('FQ13L30-') for oid in candidates),
                finite_id_scope='Three new finite IDs link explicit coefficient tensors within the complete sector through 31. Additional lengths require an explicit equivalence check.',
                table_sha256=sha(table),evidence={str(p.resolve().relative_to(D2)):sha(p) for p in evidence})
    (args.destination/'certificate.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(raw),len(seen),len(candidates),len(output),flush=True)


if __name__=='__main__':
    main()
