"""Check and combine positive length-30 parent scans after all registered buckets finish."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shlex
import subprocess
import sys

from check_arrays import HERE, sha
from cluster_transport import transport
from extension_action import D2, read


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--require-complete',action='store_true')
    args=parser.parse_args()
    assert __debug__
    root=args.root
    proof=read(root/'audit.json')
    siteinfo=read(D2/'cluster/config.json')['clusters']
    samples={r['receipt_sha256']:root/tag for tag,r in proof['buckets'].items()}
    assert len(samples)==len(proof['buckets'])
    for h,path in samples.items():
        assert sha(path/'sample.json')==h
    registrations={}
    for path in (D2/'cluster').glob('ten-restrict-*.json'):
        reg=read(path)
        if 'source' not in reg or 'remote_output' not in reg:
            continue
        stage=D2/'staging'/reg['source']
        meta=read(stage/'manifest.json')
        ref=meta['parent_receipt_sha256']
        if ref not in samples:
            continue
        assert meta['parent_normal_orbits'] and meta['four_word_selection'] and not meta['save_all_hashes']
        assert meta['first']==0 and meta['end']==meta['parents']==read(samples[ref]/'sample.json')['parents']
        assert sha(stage/'manifest.json')==reg['input_sha256'] and ref not in registrations
        registrations[ref]=(reg,stage)
    totals=Counter(); all_hits=set();complete={}
    if args.fetch:
        for site,host,sock in [('engaging','a_wills@orcd-login.mit.edu','engaging-a_wills.sock'),
                               ('perlmutter','adam@perlmutter.nersc.gov','perlmutter-adam.sock')]:
            ssh=['ssh','-S',str(Path.home()/'.ssh'/sock),'-o','BatchMode=yes','-o','ProxyCommand=false']
            jobs=[r for r,_ in registrations.values() if r['site']==site]
            if not jobs:
                continue
            command=['bash','-c','for d in "$@"; do if test -f "$d/search.json"; then basename "$d"; fi; done','readiness',
                     *(r['remote_output'] for r in jobs)]
            ready=set(transport([*ssh,host,shlex.join(command)],capture=True).splitlines())
            assert ready<={r['source'] for r in jobs}
            for reg in jobs:
                name=reg['source']
                if name not in ready:continue
                dest=D2/'results'/site/name
                if dest.exists() and (dest/'retrieved.json').exists():continue
                assert reg['remote_output']==siteinfo[site]['scratch']+'/results/'+name
                dest.mkdir(exist_ok=True)
                transport(['rsync','-az','-e',shlex.join(ssh),'--include=hits*.txt','--include=hits*.json',
                    '--include=search.json','--exclude=*',host+':'+reg['remote_output']+'/',str(dest)+'/'])
                (dest/'retrieved.json').write_text(json.dumps(dict(report_sha256=sha(dest/'search.json')))+'\n')
    for ref,(reg,stage) in registrations.items():
        parent=samples[ref]; name=reg['source'];folder=D2/'results'/reg['site']/name
        if not (folder/'retrieved.json').exists():continue
        assert read(folder/'retrieved.json')['report_sha256']==sha(folder/'search.json')
        audit=parent/'restriction-audit.json'
        if not audit.exists():
            subprocess.run([sys.executable,'-B',str(HERE/'audit_restriction_pilot.py'),str(parent),str(audit),str(folder)],check=True)
        a=read(audit)
        assert a['status']=='PASS' and a['physical_source_sha256']==sha(parent/'parents-u32be.bin')
        assert a['shards'][0]['run_sha256']==sha(folder/'search.json') and a['sample_sha256']==ref
        assert sha(folder/'hits.txt')==read(folder/'search.json')['hits_sha256']
        found={int(line.split()[0]) for line in (folder/'hits.txt').open('rb')}
        assert len(found)==a['distinct_target_classes']
        for field in ('parents','normals','projective','selected_projective','intrinsic10','individually_placed_hits'):
            totals[field]+=a[field]
        all_hits.update(found)
        complete[parent.name]=dict(directory=str(folder.relative_to(D2)),receipt_sha256=sha(audit),distinct_hits=len(found))
    print('Audited buckets',len(complete),'of',len(samples),'parents',totals['parents'],'positive classes',len(all_hits),flush=True)
    if len(complete)!=len(samples):
        assert not args.require_complete
        return
    assert totals['parents']==proof['distinct_new_parents'] and totals['normals']==2047*totals['parents']
    output=dict(status='PASS',**totals,distinct_hits=len(all_hits),buckets=complete,scope='Additional native pilot parents at length 30.',
                merged_sample_sha256=sha(root/'audit.json'),length26_control_sha256=sha(D2/'results/restriction10-orbits26/audit.json'),
                length28_control_sha256=sha(D2/'results/restriction10-orbits28/audit.json'),source_sha256=sha(Path(__file__)))
    (root/'restriction-coverage.json').write_text(json.dumps(output,indent=2)+'\n')


if __name__=='__main__':
    main()
