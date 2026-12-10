"""Prove that every Pareto-optimal exact-length-29 cost has a strictly earlier dominator."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'verification'))
from audit_cutoff import verify_matrix,sha
spec=importlib.util.spec_from_file_location('physical_basis',D2/'baseline/projective_processing/verify.py')
physical_basis=importlib.util.module_from_spec(spec);spec.loader.exec_module(physical_basis)

def read(p):return json.loads(p.read_bytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    assert __debug__ and not args.output.exists() and args.workers>0
    completion=D2/'analysis/n29-native-pilot/engaging-completion.json'
    c=read(completion);assert c['complete'] and c['interval']==[29,29] and c['continuous_certified_cutoff_advanced'] is False
    for name,digest in c['evidence'].items():assert sha(D2/name)==digest
    odd=D2/'results/interval29-layers-n29-8606f6bfae19abac.json'
    data=read(odd)
    assert data['complete'] and data['coverage']['29']['complete'] and sha(odd)==c['evidence'][str(odd.relative_to(D2))]
    earlier=D2/'results/frontier-through28-projective-partial.json'
    index=defaultdict(list)
    for r in read(earlier)['protocols']:
        index[r['output_id']].append(r)
    exe=D2/'baseline/length30_31/build-local/tensor-worker-length31'
    build=exe.with_suffix('.build.json');assert sha(exe)==read(build)['binary_sha256']
    def check(r):
        verify_matrix(r)
        physical=[int(s[::-1],2) for s in r['generator_matrix_rows']]
        if 'logical_rows' in r:assert physical==r['logical_rows']+r['check_rows']
        logical=physical[:r['k']]
        answer=subprocess.check_output([str(exe),'--witness',str(r['k']),*map(str,logical)],text=True)
        res=json.loads(answer)
        assert res['output_words']==r['output_words'] and res['intrinsic_k']==r['intrinsic_k']
        assert res['canonicalization']==r['canonicalization']
        masks=res['witness']['basis_in_logical_rows']
        physical_basis.replay_basis(dict(logical_rows=logical,intrinsic_k=r['intrinsic_k']),
                                    masks,r['intrinsic_k'],r['output_words'])
        return masks
    def pair(row):
        ds=[q for q in index[row['output_id']] if q['n']<29 and q['N']<=row['N'] and q['w']<=row['w']]
        early=min(ds,key=lambda r:(r['n'],r['N'],r['w']))
        assert early['output_words']==row['output_words']
        return dict(output_id=row['output_id'],odd_cost=[29,row['N'],row['w']],odd_basis=check(row),
                    earlier_cost=[early['n'],early['N'],early['w']],earlier_basis=check(early),
                    earlier_matrix=early['generator_matrix_rows'],earlier_schedule=early['schedule'])
    with ThreadPoolExecutor(max_workers=args.workers) as pool:pairs=list(pool.map(pair,data['protocols']))
    assert len(pairs)==c['isolated_pareto_rows']
    doc=dict(schema='d2-length29-strict-earlier-dominance-v1',status='PASS',exact_distance=2,exact_length=29,
             isolated_rows=len(pairs),new_pareto_triples=0,earlier_witness_lengths=Counter(x['earlier_cost'][0] for x in pairs),
             witnesses=pairs,earlier_file=str(earlier.relative_to(D2)),earlier_sha256=sha(earlier),odd_sha256=sha(odd),
             completion_sha256=sha(completion),worker_sha256=sha(exe),build_sha256=sha(build),verifier_sha256=sha(D2/'verification/audit_cutoff.py'),
             basis_verifier_sha256=sha(D2/'baseline/projective_processing/verify.py'),source_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(doc,separators=(',',':'))+'\n')
    print(len(pairs),doc['earlier_witness_lengths'],flush=True)


if __name__=='__main__':main()
