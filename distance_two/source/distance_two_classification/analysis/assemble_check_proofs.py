"""Assemble verified proof chunks into a full native task selection and exclusion certificate."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from propose_logical_pruning import reasons
from verify_logical_pruning import independently_applicable

HERE=Path(__file__).resolve().parent


def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(4<<20),b''):digest.update(block)
    return digest.hexdigest()


def save(path,value):
    temp=path.with_suffix('.tmp');path.parent.mkdir(parents=True,exist_ok=True)
    with temp.open('w') as stream:json.dump(value,stream,separators=(',',':'));stream.write('\n')
    temp.replace(path)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('domain',type=Path);p.add_argument('folders',type=Path,nargs='+')
    for name in ('certificate','selection','audit'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    if not __debug__ or any(f.exists() for f in (a.certificate,a.selection,a.audit)):raise ValueError('Use enabled assertions and fresh output paths')
    domain=json.loads(a.domain.read_bytes());source_name,source_hash=next(iter(domain['sources'].items()));source_path=Path(source_name)
    assert len(domain['sources'])==1 and sha(source_path)==source_hash
    length=domain['minimum_length'];assert length==domain['maximum_length'];stored=json.loads(source_path.read_bytes())
    expected=[c for c in stored['check_spaces'] if c['n']==length];del stored
    assert expected==domain['check_spaces'] and len({c['id'] for c in expected})==len(expected)
    inventory={};merged={};ks={};pos=0;counts=Counter();receipts={}
    for folder in a.folders:
        for file in sorted(folder.glob('checks-*.receipt.json')):
            item=json.loads(file.read_bytes());identity=item['inputs'];start=identity['first_check_index'];artifact=file.with_suffix('').with_suffix('.json')
            if start in receipts:
                assert item==receipts[start][0];continue
            receipts[start]=(item,file,artifact)
    for start,(item,file,artifact) in sorted(receipts.items()):
        identity=item['inputs'];assert start==pos and identity['schema']=='d2-verified-check-proofs-v1' and identity['length']==length
        assert identity['source_sha256']==source_hash and identity['check_count']==len(expected)
        assert identity['generator_sha256']==sha(HERE/'propose_logical_pruning.py') and identity['verifier_sha256']==sha(HERE/'verify_logical_pruning.py') and identity['driver_sha256']==sha(HERE/'parallel_check_proofs.py')
        assert sha(artifact)==item['sha256'];records=json.loads(artifact.read_bytes());assert len(records)==identity['group_size']
        task_count=retained=0
        for check,record in zip(expected[pos:pos+len(records)],records,strict=True):
            h=check['id'];assert record['check_space_id']==h;merged[h]=record['analysis'];ks[h]=set(record['retained_k']);retained+=len(ks[h]);task_count+=length//2-check['r']
        assert (task_count,retained)==(item['task_count'],item['retained']);inventory[str(file)]={'sha256':sha(file),'records_sha256':item['sha256']};pos+=len(records)
    assert pos==len(expected)
    excluded=[];survivors=[];index=0
    for check in expected:
        h=check['id'];info=merged[h]
        for k in range(1,length//2-check['r']+1):
            task=domain['tasks'][index];assert task==dict(index=index,check_space_id=h,n=length,r=check['r'],k=k,check_rows=check['check_rows'],supported=k<=domain['supported_logical_dimension'])
            why=reasons(task,info);assert why==independently_applicable(task,info) and (not why)==(k in ks[h]);counts['tasks']+=1
            if why:
                claim='no_isotropic_subspace' if 'alternating_rank' in why else 'no_projective_protocol' if {'unavoidable_collision','fibre_capacity'}.intersection(why) else 'zero_output_for_all_isotropic_subspaces'
                excluded.append(dict(task_index=index,check_space_id=h,claim=claim,proof_types=why));counts['excluded']+=1;counts.update(why)
            else:survivors.append(index);counts['survivors']+=1
            index+=1
    assert index==len(domain['tasks']);domain_hash=sha(a.domain)
    record=dict(schema='d2-logical-exclusion-certificates-v1',manifest=dict(path=str(a.domain),sha256=domain_hash),generator=dict(path=str(Path(__file__)),sha256=sha(Path(__file__))),minimum_length=length,maximum_length=length,task_count=index,check_analysis=merged,excluded_tasks=excluded,survivor_task_indices=survivors,counts_by_length={str(length):counts},census_semantics='These proofs exclude projective nonzero outputs. Each check was independently verified in its bound raw proof chunk.')
    save(a.certificate,record);cert_hash=sha(a.certificate);save(a.selection,dict(schema='d2-task-selection-v1',manifest_sha256=domain_hash,exclusion_certificate_sha256=cert_hash,task_count=index,selected_count=len(survivors),task_indices=survivors))
    save(a.audit,dict(passed=True,source_sha256=source_hash,domain_sha256=domain_hash,certificate_sha256=cert_hash,selection_sha256=sha(a.selection),verifier_sha256=sha(Path(__file__)),complete_checks=pos,counts=counts,receipt_inventory=inventory));print(dict(counts))

if __name__=='__main__':main()
