"""Select only unresolved tasks for a new marked-layer campaign; retain old receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from merge import read_tasks


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain',type=Path);p.add_argument('selection',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--existing',type=Path,nargs='*',default=[]);a=p.parse_args()
    domain,completed,receipts=read_tasks(a.domain,a.existing)
    selection=json.loads(a.selection.read_text());ids=selection['task_indices']
    if selection['manifest_sha256']!=digest(a.domain) or selection['selected_count']!=len(ids) or len(set(ids))!=len(ids) or any(not isinstance(i,int) or not 0<=i<len(domain['tasks']) for i in ids):raise ValueError('Invalid source selection')
    retained=a.output.with_suffix('.retained.json')
    if a.output.exists() or retained.exists():raise ValueError('Refusing to overwrite selection evidence')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    retained.write_text(json.dumps(dict(schema='d2-marked-layers-retained-receipts-v1',domain_sha256=digest(a.domain),receipts=receipts),indent=2)+'\n')
    result=dict(selection);result['task_indices']=[i for i in ids if i not in completed];result['selected_count']=len(result['task_indices'])
    result['adoption']=dict(kind='new-worker-unresolved-tasks-only',source_selection_sha256=digest(a.selection),retained_receipts_path=str(retained),retained_receipts_sha256=digest(retained),selector_sha256=digest(__file__),completed_tasks_retained=len(completed),note='A submission-time selection is a snapshot: old jobs may finish further tasks, requiring overlap equivalence checks before merge.')
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(selected=result['selected_count'],retained=len(completed))))


if __name__=='__main__':main()
