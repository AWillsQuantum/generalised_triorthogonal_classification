"""Close retained single-check levels through nine logical rows at input lengths 30 and 32."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2 / 'verification/alternating_mass'))
from pareto_coverage import mass_and_witnesses, sha


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    assert __debug__ and not args.output.exists()
    evidence = {}
    def bind(path):
        evidence[str(path.resolve().relative_to(D2))] = sha(path)
        return evidence[str(path.resolve().relative_to(D2))]
    small = D2/'verification/alternating_mass/audit-through8.json'
    independent = D2/'verification/alternating_mass/independent-group-orders-through8.json'
    mass, witnesses = mass_and_witnesses(read(small))
    assert mass == 8 and len(witnesses) == 31
    assert read(independent)['mass_audit_sha256'] == bind(small)
    assert read(independent)['exact_graph_orders_independently_recomputed']
    bind(independent)
    catalog = D2/'results/alternating-nine-global-pareto.json'
    nine = read(catalog)
    assert nine['complete_for_all_input_lengths'] and nine['output_classes'] == 317 and nine['status'] == 'PASS'
    for filename, digest in nine['evidence'].items():
        assert sha(D2/filename) == digest
    bind(catalog)
    selected30 = D2/'analysis/logical-survivors30.json'
    domain30 = D2/'data/tasks30.json'
    cover30 = D2/'results/alternating-dominance30.json'
    assert read(cover30)['selection_sha256'] == bind(selected30)
    assert read(cover30)['domain_sha256'] == bind(domain30)
    bind(cover30)
    indices = set(read(selected30)['task_indices'])
    t30 = [t for t in read(domain30)['tasks'] if t['index'] in indices and t['n'] == 30 and t['r'] == 1]
    src32 = D2/'data/selected32-complete/groups.jsonl'
    proof32 = D2/'verification/indexed_domain/selected32-33-audit.json'
    assert next(x for x in read(proof32)['lengths'] if x['n']==32)['selection_groups_sha256'] == bind(src32)
    bind(proof32)
    with src32.open() as stream:
        t32 = [p['task'] for line in stream for group in [json.loads(line)] if group['check_space']['r']==1 for p in group['task_packets']]
    levels = {}
    for n, tasks in [(30,t30),(32,t32)]:
        retained = [t for t in tasks if t['k'] <= 9]
        assert {t['k'] for t in retained} == set(range(5,10))
        for t in retained:
            assert (t['check_rows'],t['r'],t['n']) == ([(1<<n)-1],1,n)
        for t in retained:
            new = [r for r in nine['protocols'] if r['n'] == n] if t['k'] == 9 else []
            for r in new:
                assert (r['k'],r['r'],r['N'],r['w'],r['intrinsic_k'],r['d_Z']) == (9,1,10,10,9,2)
                assert r['generator_matrix_rows'][-1] == '1'*n
            assert len(new) == ((2 if n==30 else 1) if t['k']==9 else 0)
            levels[f'{n}/{t["index"]}'] = dict(task=t, exact_new_global_triples=new)
    result = dict(status='PASS', exact_distance=2, levels=levels,
                  scope='All retained single-check tasks with at most nine logical rows, at 30 and 32 inputs',
                  proof='The unit check forces an alternating tensor. Intrinsic dimension q is at most k. A globally minimal representative has N=w=q+1. For q<=8 a matching earlier matrix exists for every class. For q=9 the certified catalog supplies every minimum, including the physical unit matrices at each first input length.',
                  evidence=evidence, source_sha256=sha(Path(__file__)))
    args.output.write_text(json.dumps(result, separators=(',',':'))+'\n')
    print(len(levels), sum(len(v['exact_new_global_triples']) for v in levels.values()), flush=True)


if __name__ == '__main__':
    main()
