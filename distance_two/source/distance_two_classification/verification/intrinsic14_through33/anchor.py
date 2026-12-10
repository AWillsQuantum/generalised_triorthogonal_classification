"""Bind the length-32 projective parent ledger to the independently audited self-dual catalogue."""
from pathlib import Path
from math import factorial, prod
import argparse
import hashlib
import json


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def projective(rows):
    return len({sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(32)})==32


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full',type=Path)
    parser.add_argument('projective',type=Path)
    args=parser.parse_args()
    assert __debug__
    old=read(args.full/'independent-audit.json'); proof=read(args.projective/'q15-ledger.proof.json')
    assert old['status']=='PASS' and old['n']==32 and old['k']==15 and old['all_3295_independent_full_word_graphs']
    assert sha(args.full/'q15-ledger.jsonl')==old['native_ledger_sha256']
    assert sha(args.full/'q15-ledger.proof.json')==old['native_proof_sha256']
    assert proof['mode']=='seed' if 'mode' in proof else proof['domain']['mode']=='seed'
    assert proof['k']==15 and proof['n']==32 and proof['check_rows']==[2**32-1]
    expected={}; all_count=all_mass=0
    for line in (args.full/'q15-ledger.jsonl').open():
        rec=json.loads(line); all_count+=1; all_mass+=rec['orbit_size']
        assert rec['orbit_size']*rec['automorphism_order']==factorial(32)
        if projective(rec['logical_rows']):
            key=tuple(rec['key'])
            assert key not in expected
            expected[key]=rec['orbit_size']
    assert all_count==old['full_orbits'] and all_mass==old['full_mass']==prod(2**i+1 for i in range(1,16))
    observed={}
    for line in (args.projective/'q15-ledger.jsonl').open():
        rec=json.loads(line); key=tuple(rec['key'])
        assert key not in observed and rec['kind']=='projective_orbit' and projective(rec['logical_rows'])
        assert len(rec['logical_rows'])==15 and rec['orbit_size']*rec['automorphism_order']==factorial(32)
        observed[key]=rec['orbit_size']
    mass=sum(observed.values())
    assert observed==expected and len(observed)==proof['projective_orbits']==old['projective_orbits']
    assert mass==proof['projective_mass']==old['projective_mass']
    assert sha(args.projective/'q15-ledger.jsonl')==proof['ledger_sha256']
    output=dict(status='PASS',scope='Complete length-32 projective self-dual unit-check parents, including zero outputs.',
        full_orbits=all_count,full_mass=all_mass,independent_full_audit_sha256=sha(args.full/'independent-audit.json'),
        projective_producer_proof_sha256=sha(args.projective/'q15-ledger.proof.json'),source_sha256=sha(Path(__file__)),
        levels=[dict(n=32,k=15,projective_orbits=len(observed),projective_mass=mass,ledger_sha256=proof['ledger_sha256'])])
    (args.projective/'independent-anchor.json').write_text(json.dumps(output,indent=2)+'\n')
    print(len(observed),mass,flush=True)


if __name__=='__main__':
    main()
