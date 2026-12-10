"""Publish independently rechecked retained task packets for a bounded H cohort."""
import argparse,json,os
from pathlib import Path
from domain import Domain,sha,packed
from proofs import ANALYSIS,reasons,independently_applicable,verify_analysis


def publish(index,folder,output,first,stop,index_pin):
    if output.exists():raise ValueError('Use a fresh cohort destination')
    temporary=output.with_name(output.name+f'.building-{os.getpid()}');temporary.mkdir(parents=True)
    with Domain(index,expected_index_manifest_sha256=index_pin) as domain:
        assert domain.metadata['minimum_length']==domain.metadata['maximum_length'];length=domain.metadata['minimum_length']
        assert 0<=first<stop<=domain.metadata['check_count'] and first%128==0
        position=first;tasks=retained=groups=0;inventory={};unsupported=[]
        with (temporary/'groups.jsonl').open('w') as stream:
            for start in range(first,stop,128):
                path=folder/f'checks-{start:06d}.json';receipt_path=path.with_suffix('.receipt.json')
                receipt=json.loads(receipt_path.read_text());identity=receipt['inputs'];records=json.loads(path.read_text())
                assert identity['schema']=='d2-verified-check-proofs-v1' and identity['length']==length
                assert identity['source_sha256']==domain.manifest['source']['sha256']
                assert identity['check_count']==domain.metadata['check_count'] and identity['first_check_index']==start
                assert identity['group_size']==len(records)==min(128,domain.metadata['check_count']-start)
                assert start+len(records)<=stop and identity['chunk_size']==128
                assert identity['generator_sha256']==sha(ANALYSIS/'propose_logical_pruning.py')
                assert identity['verifier_sha256']==sha(ANALYSIS/'verify_logical_pruning.py')
                assert sha(path)==receipt['sha256']
                chunk_tasks=chunk_retained=0
                for (ordinal,begin,end,check),record in zip(domain.checks(first=start,stop=start+len(records)),records,strict=True):
                    assert ordinal==position and record['check_space_id']==check['id'];position+=1
                    data=record['analysis'];verify_analysis(check,data);ks=[]
                    for k in range(1,end-begin+1):
                        why=reasons({'k':k},data);assert why==independently_applicable({'k':k},data)
                        if not why:ks.append(k)
                    assert ks==record['retained_k'];chunk_tasks+=end-begin;chunk_retained+=len(ks)
                    if ks:
                        packets=[domain.packet(begin+k-1) for k in ks]
                        unsupported.extend(p['task']['index'] for p in packets if not p['task']['supported'])
                        group=dict(check_space=check,check_ordinal=ordinal,global_task_start=begin,global_task_stop=end,
                            quotient_dimension=data['quotient_dimension'],retained_k=ks,task_packets=packets,
                            proof=dict(chunk_sha256=receipt['sha256'],receipt_sha256=sha(receipt_path),check_space_id=check['id']))
                        stream.write(packed(group)+'\n');groups+=1
                assert (chunk_tasks,chunk_retained)==(receipt['task_count'],receipt['retained'])
                tasks+=chunk_tasks;retained+=chunk_retained
                inventory[str(path)]=sha(path);inventory[str(receipt_path)]=sha(receipt_path)
        assert position==stop
        report=dict(schema='d2-indexed-proof-cohort-v1',passed=True,index_manifest_sha256=domain.index_sha256,
            scientific_domain_sha256=domain.domain_sha256,first_check=first,stop_check=stop,
            complete_domain_task_count=domain.metadata['task_count'],cohort_checks=stop-first,cohort_tasks=tasks,
            retained_tasks=retained,excluded_tasks=tasks-retained,retained_check_groups=groups,
            unsupported_retained_tasks=unsupported,groups_sha256=sha(temporary/'groups.jsonl'),proof_inventory=inventory,
            source_sha256={str(p):sha(p) for p in [Path(__file__),Path(__file__).with_name('domain.py'),Path(__file__).with_name('proofs.py'),Path(__file__).with_name('json_stream.py'),ANALYSIS/'verify_logical_pruning.py',ANALYSIS/'propose_logical_pruning.py']},
            scope='Only this H interval is proved; unlisted H/tasks outside it remain required by the complete indexed domain.')
        (temporary/'publication.json').write_text(json.dumps(report,indent=2)+'\n');temporary.replace(output)
        return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('index',type=Path);p.add_argument('folder',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--first-check',type=int,required=True);p.add_argument('--stop-check',type=int,required=True);p.add_argument('--index-manifest-sha256',required=True)
    a=p.parse_args();r=publish(a.index,a.folder,a.output,a.first_check,a.stop_check,a.index_manifest_sha256)
    print(json.dumps({k:v for k,v in r.items() if k not in ('proof_inventory','source_sha256')}))


if __name__=='__main__':main()
