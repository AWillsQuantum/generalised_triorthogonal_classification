"""Guarded frontier integration; ordinary mergers never receive scoped receipts.

All original task coverage/exclusion/Pareto logic is imported unchanged. The
extra identity admission and output schema enforce the finite<=29 scope.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
from verify import verify,sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--identity',type=Path,required=True);p.add_argument('--identity-sha256',required=True)
    p.add_argument('--unit-receipt',type=Path,required=True);p.add_argument('--parent-identity',type=Path)
    p.add_argument('arguments',nargs=argparse.REMAINDER)
    a=p.parse_args();arguments=a.arguments[1:] if a.arguments[:1]==['--'] else a.arguments
    if not arguments:raise ValueError('Pass the frozen merge arguments after --')
    domain_path=Path(arguments[0])
    certificate=verify(a.identity,a.unit_receipt,domain_path,a.identity_sha256,a.parent_identity)
    scoped=json.loads(a.unit_receipt.read_bytes());identity=json.loads(a.identity.read_bytes());unit_index=certificate['task_index']
    sys.path.insert(0,str(HERE.parent))
    specification=importlib.util.spec_from_file_location('frozen_unit_high_base_merge',HERE.parent/'merge.py')
    base=importlib.util.module_from_spec(specification);specification.loader.exec_module(base)
    original_read=base.read_tasks;original_baseline=base.validate_baseline
    def read_tasks(domain,folders):
        if Path(domain).resolve()!=domain_path.resolve():raise ValueError('Unexpected merge domain')
        metadata,results,receipts=original_read(domain,folders)
        if unit_index in results:raise ValueError('Duplicate unit28/k13 ordinary receipt: use the explicitly verified scoped receipt only')
        if any(row['intrinsic_k']>=13 for result in results.values() for row in result['candidates']):
            raise ValueError('An unregistered intrinsic13 output attempted to enter the scoped frontier')
        results[unit_index]=dict(census=scoped['census'],candidates=scoped['candidates'])
        receipts[unit_index]=[dict(path=str(a.unit_receipt),sha256=sha(a.unit_receipt),worker_sha256=scoped['inputs']['worker_sha256'],
            identity_manifest_sha256=sha(a.identity),identity_verifier_sha256=sha(HERE/'verify.py'))]
        return metadata,results,receipts
    def baseline(path,certificate_path):
        result,record=original_baseline(path,certificate_path)
        if any(row['intrinsic_k']>=13 or row['output_id'].startswith('FQ') for row in result['protocols']):
            raise ValueError('This scoped merge requires a legacy baseline below intrinsic13')
        return result,record
    base.read_tasks=read_tasks;base.validate_baseline=baseline
    output_position=arguments.index('--output')+1
    output=Path(arguments[output_position])
    if output.exists():raise ValueError('Use a fresh scoped frontier destination')
    temporary=output.with_name(output.name+f'.unit-high-building-{os.getpid()}')
    forwarded=list(arguments);forwarded[output_position]=str(temporary)
    sys.argv=[str(HERE.parent/'merge.py'),*forwarded]
    base.main()
    result=json.loads(temporary.read_bytes())
    # A distinct frontier schema makes accidental admission by old merge and
    # certification code fail closed, including use as a future baseline.
    result['schema']='d2-scoped-output-task-frontier-v1'
    result['output_identity']=dict(manifest_path=str(a.identity),manifest_sha256=sha(a.identity),
        maximum_input_length=29,verification=certificate,guarded_merger_sha256=sha(Path(__file__)),
        frozen_merger_sha256=sha(HERE.parent/'merge.py'))
    temporary.write_text(json.dumps(result,indent=2)+'\n')
    temporary.replace(output)


if __name__=='__main__':main()
