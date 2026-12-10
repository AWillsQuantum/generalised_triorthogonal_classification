"""Compare complete raw levels from independent worker identities by marked flags."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'staged_production'))
from candidate import load_level


def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def signature(records,worker):
    data=''.join(' '.join(map(str,[c['n'],c['r'],c['k'],*c['check_rows'],*c['logical_rows']]))+'\n' for c in records)
    result=subprocess.run([str(worker.resolve())],input=data,text=True,capture_output=True,check=True)
    keys=[json.loads(s) for s in result.stdout.splitlines()]
    if len(keys)!=len(records):raise ValueError('Incorrect flag key count')
    out={}
    for c,d in zip(records,keys):
        key=tuple(d['key_words'])
        if key in out:raise ValueError('Duplicate marked-code orbit in raw level')
        out[key]=dict(scientific={k:v for k,v in c.items() if k not in {'logical_rows','check_rows'}},group_order=d['automorphism_group_order'])
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('left',type=Path);p.add_argument('right',type=Path)
    p.add_argument('--flag-checker',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    left,lc,lz=load_level(a.left);right,rc,rz=load_level(a.right)
    fields=('domain_sha256','check_space_id','n','r','k','check_rows')
    if any(left['inputs'][k]!=right['inputs'][k] for k in fields):raise ValueError('Different raw-level task identities')
    if lz!=rz:raise ValueError('Exact raw censuses differ')
    if signature(lc,a.flag_checker)!=signature(rc,a.flag_checker):raise ValueError('Raw orbit sets, weights or scientific fields differ')
    result=dict(schema='d2-marked-layer-raw-equivalence-v1',passed=True,candidate_orbits=len(lc),census=lz,
                inputs={k:left['inputs'][k] for k in fields},levels=[dict(path=str(p.resolve()),sha256=digest(p),receipt_sha256=digest(p.with_suffix('.receipt.json')),worker_sha256=r['inputs']['worker_sha256']) for p,r in [(a.left,left),(a.right,right)]],
                matched_by='original full-word marked-code canonical form',flag_checker_sha256=digest(a.flag_checker),verifier_sha256=digest(__file__),raw_loader_sha256=digest(HERE.parent/'staged_production/candidate.py'))
    if a.output.exists():raise ValueError('Refusing to overwrite equivalence evidence')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(dict(passed=True,candidate_orbits=len(lc))))


if __name__=='__main__':main()
