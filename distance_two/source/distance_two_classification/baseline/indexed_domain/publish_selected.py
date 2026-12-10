"""Export every retained task from externally pinned, completely audited proof indices."""
import argparse
from collections import Counter
import json
import hashlib
import os
from pathlib import Path
from domain import Domain, packed, sha
from proofs import ANALYSIS, Proofs, independently_applicable, reasons, verify_analysis


def publish(index, proof_index, output, index_pin, proof_pin):
    if output.exists():
        raise ValueError('Use a fresh selection destination')
    temporary = output.with_name(output.name + f'.building-{os.getpid()}')
    temporary.mkdir(parents=True)
    with Domain(index, expected_index_manifest_sha256=index_pin) as domain:
        proofs = Proofs(proof_index, domain, expected_manifest_sha256=proof_pin)
        groups = tasks = 0
        unsupported = []
        dimensions = Counter()
        ranks = Counter()
        selected_hash = hashlib.sha256()
        with (temporary / 'groups.jsonl').open('w') as stream:
            for ordinal, check_id, first, stop, mask, quotient, body in proofs.connection.execute(
                    'SELECT ordinal,check_id,task_start,task_stop,retained_mask,quotient_dimension,body '
                    'FROM proofs WHERE retained_mask!=0 ORDER BY ordinal'):
                matches = list(domain.checks(first=ordinal, stop=ordinal + 1))
                assert len(matches) == 1
                expected_ordinal, begin, end, check = matches[0]
                assert (ordinal, first, stop, check_id) == (expected_ordinal, begin, end, check['id'])
                data = json.loads(body)
                verify_analysis(check, data)
                assert quotient == data['quotient_dimension'] and 0 < mask < 1 << (stop-first)
                ks = []
                for k in range(1, stop-first+1):
                    why = reasons({'k': k}, data)
                    assert why == independently_applicable({'k': k}, data)
                    assert bool(mask & (1 << (k-1))) == (not why)
                    if not why:
                        ks.append(k)
                packets = [domain.packet(first+k-1) for k in ks]
                for packet in packets:
                    task = packet['task']
                    selected_hash.update(f'{task["index"]}\n'.encode())
                    if not task['supported']:
                        unsupported.append(task['index'])
                stream.write(packed(dict(check_space=check, check_ordinal=ordinal,
                    global_task_start=first, global_task_stop=stop, quotient_dimension=quotient,
                    retained_k=ks, task_packets=packets,
                    proof=dict(index_manifest_sha256=proofs.manifest_sha256,
                               database_sha256=proofs.manifest['database_sha256'], check_space_id=check_id)))+'\n')
                groups += 1
                tasks += len(ks)
                dimensions[quotient] += len(ks)
                ranks[check['r']] += len(ks)
        assert tasks == proofs.manifest['selected_count']
        assert proofs.manifest['task_count'] == domain.metadata['task_count']
        assert proofs.manifest['check_count'] == domain.metadata['check_count']
        report = dict(schema='d2-indexed-proof-selection-v1', passed=True,
            index_manifest_sha256=domain.index_sha256, scientific_domain_sha256=domain.domain_sha256,
            proof_manifest_sha256=proofs.manifest_sha256, first_check=0,
            stop_check=domain.metadata['check_count'], complete_domain_task_count=domain.metadata['task_count'],
            retained_tasks=tasks, excluded_tasks=proofs.manifest['excluded_count'], retained_check_groups=groups,
            unsupported_retained_tasks=unsupported, groups_sha256=sha(temporary/'groups.jsonl'),
            ordered_retained_indices_sha256=selected_hash.hexdigest(),
            retained_tasks_by_quotient_dimension=dict(sorted(dimensions.items())),
            retained_tasks_by_check_rank=dict(sorted(ranks.items())),
            source_sha256={str(p):sha(p) for p in [Path(__file__),
                Path(__file__).with_name('domain.py'),Path(__file__).with_name('proofs.py'),
                Path(__file__).with_name('json_stream.py'),
                ANALYSIS/'propose_logical_pruning.py',ANALYSIS/'verify_logical_pruning.py']},
            scope='Complete retained task selection from pinned, independently audited proof index. '
                  'Unsupported retained tasks remain required; selection is not logical-task completion.')
        proofs.close()
    (temporary/'publication.json').write_text(json.dumps(report, indent=2)+'\n')
    temporary.replace(output)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('index',type=Path);parser.add_argument('proof_index',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--index-manifest-sha256',required=True)
    parser.add_argument('--proof-manifest-sha256',required=True)
    args=parser.parse_args()
    if not __debug__:raise RuntimeError('Verification requires assertions')
    print(json.dumps(publish(args.index,args.proof_index,args.output,
                             args.index_manifest_sha256,args.proof_manifest_sha256)))


if __name__=='__main__':main()
