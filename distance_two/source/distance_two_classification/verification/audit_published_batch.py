"""Freeze a published batch and replay the staged physical and cache-chain auditor."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

D2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D2 / 'cluster'))
from submit_recorded import TARGETS


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('domain', type=Path)
    parser.add_argument('length', type=int)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('folders', nargs='+', type=Path)
    parser.add_argument('--selections', type=Path)
    parser.add_argument('--stem', default='')
    parser.add_argument('--site', choices=TARGETS)
    args = parser.parse_args()
    assert __debug__ and not args.snapshot.exists()
    args.snapshot.mkdir(parents=True)
    domain_hash = sha(args.domain)
    inventory = {}
    for folder in args.folders:
        lane = folder.name.removeprefix(args.stem)
        if args.selections:
            selected = json.loads((args.selections / f'selection-{lane}.json').read_bytes())
            assert selected['manifest_sha256'] == domain_hash
            paths = [folder / f'task-{i:06}-orbits.json' for i in selected['task_indices']]
        else:
            paths = sorted(folder.glob('task-*-orbits.json'))
        if not paths:
            continue
        dest = args.snapshot / lane
        dest.mkdir()
        needed = set()
        indices = []
        for path in paths:
            d = json.loads(path.read_bytes())
            idx = d['inputs']['task']['index']
            assert d['inputs']['task']['n'] == args.length and d['inputs']['domain_sha256'] == domain_hash
            indices.append(idx)
            link = dest / path.name
            link.symlink_to(os.path.relpath(path, dest))
            for entry in d['staged_evidence']['candidate_caches']:
                for op in ('width', 'canonical'):
                    cache = Path(entry[op+'_path'])
                    assert cache.parts[0] == 'candidate-cache' and '..' not in cache.parts
                    if not (folder / cache).exists():
                        needed.add(str(cache))
        if needed:
            if not args.site:
                raise ValueError(f'{folder} is missing {len(needed)} cache files')
            config = json.loads((D2/'cluster/config.json').read_bytes())['clusters'][args.site]
            sock, host = TARGETS[args.site]
            assert folder.resolve().parent == D2/'results'/args.site
            transport = ['ssh','-S',str(Path.home()/'.ssh'/sock),'-o','BatchMode=yes','-o','ProxyCommand=false']
            subprocess.run(['rsync','-az','--files-from=-','-e',shlex.join(transport),
                            host+':'+config['scratch']+'/results/'+folder.name+'/',str(folder)+'/'],
                           input='\n'.join(sorted(needed))+'\n',text=True,check=True)
        for name in ('raw-cache','candidate-cache'):
            if (folder/name).exists():
                (dest/name).symlink_to(os.path.relpath(folder/name,dest),target_is_directory=True)
        selection = dest/'selection.json'
        selection.write_text(json.dumps(dict(manifest_sha256=domain_hash,task_indices=indices))+'\n')
        report = dest/'audit.json'
        subprocess.run([sys.executable,'-B',str(D2/'analysis/audit_staged_receipts.py'),str(args.domain),
                        str(selection),str(dest),'--minimum-length',str(args.length),'--maximum-length',
                        str(args.length),'--output',str(report)],check=True,stdout=subprocess.DEVNULL)
        audit = json.loads(report.read_bytes())
        assert audit['status']=='PASS' and audit['received_tasks']==len(set(indices))==len(indices)
        inventory[lane]=dict(tasks=len(indices),candidates=audit['candidates'],sha256=sha(report))
        print(lane,len(indices),audit['candidates'],flush=True)
    assert inventory
    final=dict(domain_sha256=domain_hash,length=args.length,audits=inventory,
               task_receipts=sum(x['tasks'] for x in inventory.values()),
               candidate_receipts=sum(x['candidates'] for x in inventory.values()))
    (args.snapshot/'publication.json').write_text(json.dumps(final,indent=2)+'\n')


if __name__ == '__main__':
    main()
