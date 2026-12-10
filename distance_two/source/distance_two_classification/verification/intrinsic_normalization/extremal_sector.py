"""Classify the maximum intrinsic dimension through n+1 from the complete self-dual unit census."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from batch import physical_words, sha, verify, xor_rows
from test_normalize import D2, intrinsic

sys.path.insert(0, str(D2 / 'baseline/selfdual_descent'))
from unit_level import full_mass, materialize
sys.path.insert(0, str(D2.parent / 'research/verification'))
from width import schedule


def reviewed_builds(corpus_file, profile, parts, n):
    here=Path(__file__).resolve().parent
    source=here/'normalize.cpp'
    review=here/'independent-audit.json'
    reviewed=json.loads(review.read_bytes())
    assert reviewed['status']=='PASS' and reviewed['source_sha256']==sha(source)
    descriptor=here/'descriptor.build.json'
    hashes=json.loads(descriptor.read_bytes())['hashes']
    assert hashes=={f:sha(here/f) for f in ('normalize.cpp','descriptor.cpp','descriptor')}
    assert profile['binary_sha256']==hashes['descriptor'] and profile['verifier_sha256']==sha(here/'profile_domain.py')
    local=here/'build.json'
    l=json.loads(local.read_bytes())
    assert l['code_sha256']==sha(source) and l['binary_sha256']==sha(here/'normalize')==reviewed['binary_sha256']
    library=next(D2.parent/path for path in l['libraries'] if path.endswith('/libbliss-checked.a'))
    assert sha(library)==l['libraries'][str(library.relative_to(D2.parent))]
    engaging=here/'build-engaging'
    remote=engaging/'normalize.build.json'
    e=json.loads(remote.read_bytes());r=e['inputs']
    assert r['source_sha256']==sha(source) and e['binary_sha256']==sha(engaging/'normalize')
    assert r['checked_library_provenance_sha256']==sha(engaging/'bliss-build.json')
    assert r['bliss_sha256']==sha(engaging/'bliss-libbliss-checked.a')==json.loads((engaging/'bliss-build.json').read_bytes())['library_sha256']
    release=D2/'staging'/('intrinsic-'+r['manifest_sha256'][:16]);manifest=release/'manifest.json'
    assert sha(manifest)==r['manifest_sha256']
    for filename, expected in json.loads(manifest.read_bytes()).items():
        assert sha(release/filename)==expected==sha(here/filename)
    builds={(sha(local),l['binary_sha256']),(sha(remote),e['binary_sha256'])}
    replay=here/f'local-cross-replay-n{n}.json'
    verified=json.loads(replay.read_bytes())
    assert verified['passed'] and verified['corpus_sha256']==sha(corpus_file) and verified['local_worker_sha256']==l['binary_sha256']
    assert verified['verifier_sha256']==sha(here/'replay_corpus.py') and verified['parts']=={part.name:sha(part) for part in parts}
    docs=[source,review,descriptor,here/'descriptor.cpp',here/'descriptor',here/'profile_domain.py',local,
          here/'normalize',library,remote,engaging/'normalize',engaging/'bliss-build.json',engaging/'bliss-libbliss-checked.a',
          manifest,replay,here/'replay_corpus.py',here/'batch.py']
    return builds,docs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('corpus', type=Path)
    p.add_argument('profile', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('parts', type=Path, nargs='+')
    p.add_argument('--pair-proof', type=Path)
    args = p.parse_args()
    corpus_file = args.corpus / 'corpus.json'
    corpus = json.loads(corpus_file.read_bytes())
    n, k = corpus['n'], corpus['k']
    assert __debug__ and n == 2*(k+1) and n in (28, 30, 32)
    source = D2 / corpus['origin']
    proof_file = source.with_name(f'q{k:02}-ledger.proof.json')
    proof = json.loads(proof_file.read_bytes())
    assert (proof['n'],proof['k'],proof['mass']) == (n,k,full_mass(n,k))
    assert sha(proof_file) == corpus['source_proof_sha256']
    assert sha(source) == corpus['raw_sha256'] == proof['raw_sha256']
    assert sha(source.with_name(f'q{k:02}-ledger.jsonl')) == proof['ledger_sha256']
    raw_lines = source.read_bytes().splitlines(keepends=True)
    assert json.loads(raw_lines.pop()) == proof['census']
    inputs = [json.loads(s) for s in (args.corpus/'inputs.jsonl').open()]
    profile = json.loads(args.profile.read_bytes())
    assert profile['corpus_sha256'] == sha(corpus_file)
    assert profile['inputs_sha256'] == corpus['inputs_sha256'] == sha(args.corpus/'inputs.jsonl')
    assert len(inputs) == len(raw_lines) == profile['records'] == proof['census']['nonzero_representatives']
    builds, closure = reviewed_builds(corpus_file, profile, args.parts, n)
    partition = {}
    for f in args.parts:
        receipt = json.loads(f.with_suffix('.receipt.json').read_bytes())
        ident = receipt['identity']
        assert (ident['build_sha256'],ident['worker_sha256']) in builds
        assert receipt['complete'] and ident['corpus_sha256'] == sha(corpus_file) and receipt['data_sha256'] == sha(f)
        assert ident['input_sha256'] == corpus['inputs_sha256'] and ident['driver_sha256'] == sha(Path(__file__).parent/'batch.py')
        entries = [json.loads(s) for s in f.open()]
        assert [i for i,_ in entries] == list(range(ident['part'],len(inputs),ident['parts']))
        assert len(entries)==receipt['rows'] and sum(a['bounded'] for _,a in entries)==receipt['bounded']
        for i, answer in entries:
            if i in partition:assert partition[i]==answer
            partition[i]=answer
    assert set(partition) == set(range(len(inputs)))
    unbounded = {}
    for g in profile['unbounded_groups']:
        label = g['descriptor_sha256']
        values = profile['descriptors'][label]
        clean = json.dumps([g['q'], values], separators=(',', ':')).encode()
        assert hashlib.sha256(clean).hexdigest() == label
        for i in g['indices']:
            assert i not in unbounded and len(inputs[i]['intrinsic_physical_rows']) == g['q']
            unbounded[i] = (label, g['indices'])
    assert {i for i,v in partition.items() if not v['bounded']} == set(unbounded)
    assert Counter(v['q'] for v in partition.values() if v['bounded']) == {int(key):v for key,v in profile['bounded_by_q'].items()}
    resolved_pairs = {}
    if args.pair_proof:
        certificate = json.loads(args.pair_proof.read_bytes())
        assert certificate['status']=='PASS' and certificate['q']==k
        assert certificate['corpus_sha256']==sha(corpus_file) and certificate['inputs_sha256']==corpus['inputs_sha256']
        assert certificate['raw_sha256']==sha(source) and certificate['source_proof_sha256']==sha(proof_file)
        i, j = certificate['left_index'], certificate['right_index']
        assert unbounded[i]==unbounded[j] and set(unbounded[i][1])=={i,j}
        vectors = certificate['left_standard_basis_in_right_coordinates']
        rows = inputs[j]['intrinsic_physical_rows']
        check = dict(q=k, bounded=True, basis=vectors, words=inputs[i]['words'])
        verify(inputs[j], check)
        assert physical_words([xor_rows(rows,v) for v in vectors])==inputs[i]['words']
        resolved_pairs[i]=dict(basis_in_physical_logicals=[1<<a for a in range(k)],coefficient_words=inputs[i]['words'])
        resolved_pairs[j]=dict(basis_in_physical_logicals=vectors,coefficient_words=inputs[i]['words'])
    matches = defaultdict(list)
    unresolved = []
    for i, (line, item) in enumerate(zip(raw_lines, inputs, strict=True)):
        raw = json.loads(line)
        assert item['index'] == i and item['raw_record_sha256'] == hashlib.sha256(line).hexdigest()
        assert item['intrinsic_physical_rows'] == intrinsic(raw)
        assert raw['n']==n and raw['k']==k and raw['r']==1 and raw['check_rows']==[(1<<n)-1]
        assert materialize(raw['logical_rows'],n)==(True,raw['intrinsic_k'])
        answer = partition[i]
        verify(item, answer)
        if raw['intrinsic_k'] != k:continue
        assert raw['d_Z']==2 and raw['error_coefficient']==n*(n-1)//2
        if answer['bounded']:
            label = 'bounded-' + ''.join(f'{x:016x}' for x in answer['words'])
            evidence = dict(basis_in_physical_logicals=answer['basis'], coefficient_words=answer['words'])
        else:
            label, tied = unbounded[i]
            if i in resolved_pairs:
                evidence = resolved_pairs[i]
                label = 'equivalent-pair-' + label
            elif len(tied)==1:
                label = 'singleton-' + label
                evidence = dict(descriptor_sha256=unbounded[i][0], coefficient_words=physical_words(raw['logical_rows']))
            else:
                unresolved.append(i)
                continue
        matches[label].append(dict(index=i, **evidence))
    frontier=[]
    for label, entries in sorted(matches.items()):
        raw=json.loads(raw_lines[entries[0]['index']])
        matrix=[format(w,f'0{n}b')[::-1] for w in raw['logical_rows']+raw['check_rows']]
        timing=schedule(matrix,k,list(range(1,n+1)))
        assert timing['width']==k+1
        frontier.append(dict(local_output_label=label,n=n,N=k+1,w=k+1,generator_matrix_rows=matrix,schedule=timing,physical_representatives=entries))
    report=dict(schema='d2-maximum-intrinsic-sector-v1',sector_complete=not unresolved,minimum_input_length=1,
        maximum_input_length=n+1,exact_distance=2,intrinsic_dimension=k,
        selection='Zero-column-reduced Pareto counts. The bound on full row rank and even weight of a full-support rank-one check force n=2(k+1), r=1 and physical dimension k for this intrinsic sector.',
        width_proof='At the final input the prefix has rank N and the nonempty suffix has check rank one. Every displayed schedule attains k+1.',
        label_scope='Local labels for this finite sector. Each singleton has a different invariant descriptor from every other unbounded physical tensor at this intrinsic dimension. Bounded equalities have explicit bases.',
        complete_physical_flags=proof['orbits'],projective_candidates=len(inputs),physical_candidates_at_intrinsic_dimension=sum(x['q']==k for x in partition.values()),
        classified_output_classes=len(frontier),unresolved_physical_indices=unresolved,frontier=frontier,
        evidence={str(f.resolve().relative_to(D2)):sha(f) for f in [source,proof_file,corpus_file,args.profile,*closure,*args.parts,
            *[f.with_suffix('.receipt.json') for f in args.parts],Path(__file__),D2/'METHOD.md',*([args.pair_proof] if args.pair_proof else [])]})
    args.output.write_text(json.dumps(report,separators=(',',':'))+'\n')
    print(n,k,'outputs',len(frontier),'physical',report['physical_candidates_at_intrinsic_dimension'],'open',unresolved)


if __name__=='__main__':main()
