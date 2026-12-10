"""Add independent tensor-radical replay to the frozen indexed receipt auditor.

The first auditor and its existing snapshots remain byte-for-byte unchanged.
This derivative publishes its enlarged audit only after every extra check.
"""
import json
import os
from pathlib import Path
import sys
import physical_receipts as original

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1];ROOT=D2.parent
PARENT_SHA256=''

def intrinsic(rows):
    pairs=[(a,b) for a in range(len(rows)) for b in range(a,len(rows))]
    pivots={}
    for row in rows:
        vector=sum(((row&rows[a]&rows[b]).bit_count()%2)<<i for i,(a,b) in enumerate(pairs))
        while vector:
            bit=(vector&-vector).bit_length()-1
            if bit not in pivots:pivots[bit]=vector;break
            vector^=pivots[bit]
    return len(pivots)

def main():
    position=sys.argv.index('--snapshot')+1;final=Path(sys.argv[position])
    if final.exists():raise ValueError('Use a fresh immutable audit destination')
    building=final.with_name(final.name+f'.building-{os.getpid()}');sys.argv[position]=str(building)
    original.main()
    report=original.read(building/'audit.json');checked=0
    for entry in report['receipts']:
        path=building/entry['folder']/f'task-{entry["index"]:06d}-orbits.json';receipt=original.read(path)
        assert original.sha(path)==entry['receipt_sha256']
        for candidate in receipt['candidates']:
            assert intrinsic(candidate['logical_rows'])==candidate['intrinsic_k']
            checked+=1
    report['independent_tensor_radical_checked']=True
    report['tensor_rank_candidate_receipts_checked']=checked
    for path in [Path(__file__),Path(original.__file__),ROOT/'code/code/protocol_checks.py',ROOT/'research/verification/width.py']:
        report['sources'][str(path.resolve().relative_to(ROOT))]=original.sha(path)
    report['verifier_derivative']='Independent low-pivot tensor rank plus frozen staged physical/cache audit'
    (building/'audit.json').write_text(json.dumps(report,indent=2)+'\n');building.replace(final)
    print(json.dumps(dict(status='PASS',audit=str(final/'audit.json'),unique_tasks=report['unique_tasks'],
        unique_candidates=report['unique_candidates'],independent_tensor_radical_checked=True)))

if __name__=='__main__':main()
