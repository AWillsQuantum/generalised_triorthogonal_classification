"""Add saturated receipts to a fixed merge after validating each overlapping orbit set."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'marked_layers'))
from compare_receipts import compare, digest, validated


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('frontier',type=Path)
    p.add_argument('saturated',type=Path)
    p.add_argument('destination',type=Path)
    p.add_argument('--flag-checker',type=Path,required=True)
    a=p.parse_args()
    frontier=json.loads(a.frontier.read_bytes())
    inventory=frontier['receipt_inventory']
    complete=json.loads((a.saturated/'complete.json').read_bytes())
    assert complete['raw_summary_sha256']==digest(a.saturated/'summary.json')
    extra=list(sorted(a.saturated.glob('task-*-orbits.json')))
    assert len(extra)==complete['completed']
    chosen={}
    for idx,entries in inventory.items():
        path=Path(entries[0]['path'])
        assert digest(path)==entries[0]['sha256']
        chosen[int(idx)]=path
    overlapped={};added=[]
    for path in extra:
        b=validated(path)
        idx=b['inputs']['task']['index']
        assert b['inputs']['domain_sha256']==frontier['domain_sha256']
        if idx in chosen:
            old=chosen[idx]
            if b['candidates']:
                result=compare(old,path,a.flag_checker)
                assert result['passed']
                mode='marked flag and physical parameters'
            else:
                original=validated(old)
                assert original['inputs']['task']==b['inputs']['task'] and original['census']==b['census'] and original['candidates']==[]
                mode='equal complete census with zero candidates'
            overlapped[idx]=dict(first_sha256=digest(old),second_sha256=digest(path),test=mode)
        else:
            chosen[idx]=path
            added.append(idx)
    record=dict(primary_frontier_sha256=digest(a.frontier),alternate_complete_sha256=digest(a.saturated/'complete.json'),
                comparator_sha256=digest(HERE.parent/'marked_layers/compare_receipts.py'),flag_checker_sha256=digest(a.flag_checker),
                overlapping=overlapped,new_indices=added,chosen={i:dict(path=str(f),sha256=digest(f)) for i,f in chosen.items()})
    a.destination.parent.mkdir(exist_ok=True,parents=True)
    assert not a.destination.exists()
    with TemporaryDirectory(dir=a.destination.parent) as tmp:
        work=Path(tmp)/a.destination.name
        work.mkdir()
        for i,source in chosen.items():
            (work/f'task-{i:06}-orbits.json').symlink_to(os.path.relpath(source.resolve(),a.destination.resolve()))
        (work/'receipt-selection.json').write_text(json.dumps(record,indent=1)+'\n')
        work.rename(a.destination)
    print(len(chosen),'total receipts;',len(added),'new task indices;',len(overlapped),'independent overlaps',flush=True)


if __name__=='__main__':main()
