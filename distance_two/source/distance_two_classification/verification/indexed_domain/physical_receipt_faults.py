"""Hostile cache/source/scheme checks against a real n33 control receipt."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import physical_receipts as auditor

HERE=Path(__file__).resolve().parent
def write(path,value):path.write_text(json.dumps(value)+'\n')
def main():
    root=HERE/'physical33-control-final';folder=next(p for p in root.iterdir() if p.is_dir());registry,_=auditor.builds()
    path=next(p for p in folder.glob('task-*-orbits.json') if auditor.read(p)['candidates'])
    original=auditor.read(path);task=original['inputs']['task'];domain=original['inputs']['domain_sha256'];passed=[]
    with tempfile.TemporaryDirectory(prefix='physical-cache-fault-',dir=HERE) as temp:
        work=Path(temp)
        def test(name,mutate,message=None):
            target=work/name;shutil.copytree(folder,target);receipt=copy.deepcopy(original);mutate(receipt,target);write(target/path.name,receipt)
            try:auditor.audit_task(target/path.name,target,task,domain,registry)
            except (AssertionError,ValueError,KeyError) as error:
                if message:assert message in str(error)
                passed.append(dict(case=name,status='rejected'));return
            raise AssertionError('Invalid input accepted: '+name)
        test('unknown_compiled_worker',lambda d,p:d['inputs'].update(worker_sha256='0'*64),'Unregistered compiled')
        test('missing_scientific_source',lambda d,p:d['inputs']['source_sha256'].pop('candidate.py'),'source closure')
        test('wrong_width',lambda d,p:d['candidates'][0].update(w=d['candidates'][0]['w']+1))
        test('unknown_tensor_scheme',lambda d,p:d['candidates'][0].update(canonicalization='unreviewed-q14-solver'))
        test('wrong_task_index',lambda d,p:d['inputs']['task'].update(index=task['index']+1))
        def cache_fault(d,p,key,value):
            binding=d['staged_evidence']['candidate_caches'][0];cachepath=p/binding['canonical_path'];cache=auditor.read(cachepath)
            if key=='schema':cache['schema']=value
            else:cache['inputs'][key]=value
            write(cachepath,cache);binding['canonical_sha256']=auditor.sha(cachepath)
        test('rebound_wrong_cache_schema',lambda d,p:cache_fault(d,p,'schema','invented-cache-schema'))
        test('rebound_wrong_matrix_identity',lambda d,p:cache_fault(d,p,'full_matrix_sha256','0'*64))
        test('rebound_wrong_tensor_binary',lambda d,p:cache_fault(d,p,'tensor_worker_sha256','0'*64))
        def intrinsic14(d,p):
            binding=d['staged_evidence'];receiptpath=p/binding['raw_level_receipt'];rawreceipt=auditor.read(receiptpath)
            rawpath=receiptpath.with_name(receiptpath.name.replace('.receipt.json','.jsonl'));rows=[json.loads(s) for s in rawpath.open()]
            rows[0]['intrinsic_k']=14;d['candidates'][0]['intrinsic_k']=14
            rawpath.write_text(''.join(json.dumps(r)+'\n' for r in rows));digest=auditor.sha(rawpath)
            rawreceipt['stdout_sha256']=digest;write(receiptpath,rawreceipt);binding['raw_level_receipt_sha256']=auditor.sha(receiptpath)
            d['worker_stdout_sha256']=digest;d['inputs']['execution']['raw_level_stdout_sha256']=digest
        test('coherently_rebound_intrinsic14',intrinsic14,'Intrinsic14 canonicalization is not admitted')
    output=HERE/'physical-receipt-fault-audit.json';assert not output.exists()
    report=dict(status='PASS',tests=passed,control_receipt_sha256=auditor.sha(path),control_audit_sha256=auditor.sha(root/'audit.json'),
        sources={p.name:auditor.sha(p) for p in [Path(__file__),HERE/'physical_receipts.py',HERE/'physical_receipts_v2.py']})
    write(output,report);print(json.dumps(dict(status='PASS',tests=len(passed))))
if __name__=='__main__':main()
