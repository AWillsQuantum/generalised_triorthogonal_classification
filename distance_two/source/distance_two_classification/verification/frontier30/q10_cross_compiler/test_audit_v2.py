"""Positive alternative-representative and negative replay controls; no search."""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('cross_replay', HERE/'audit_v2.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)

def rejected(call):
    try:
        call()
    except ValueError:
        return True
    raise AssertionError('Corrupt input accepted')

stage, _ = a.authenticate_stage(a.E_STAGE, a.E_PIN)
native, build = a.replay_build(stage)
source = a.D/'results/engaging'/a.E_STAGE/'part-00004/scan/hits.txt'
record = tuple(map(int,source.read_text().splitlines()[0].split()))
rows = list(record[2:])
rows[0] ^= rows[1]  # Logical CNOT, with no change of output class.
rows[2] ^= (1 << 30)-1  # Check addition leaves the trilinear quotient unchanged.
transformed = (*record[:2], *rows)
assert transformed != record
a.replay_records([record, transformed], native)
differences = a.compare_records([record],[transformed],'admissible-alternative')
assert len(differences) == 1 and differences[0]['cost'] == dict(n=30,N=11,w=11)
checks = {
    'different_admissible_rows_same_replayed_class_and_cost': True,
    'representative_difference_retained': differences[0]['engaging'] != differences[0]['apple'],
    'changed_class_key_rejected': rejected(lambda:a.replay_records([(record[0],record[1]^1,*record[2:])],native)),
    'dependent_physical_rows_rejected': rejected(lambda:a.physical([rows[0],rows[0],*rows[2:]])),
    'out_of_range_physical_mask_rejected': rejected(lambda:a.physical([rows[0]|(1<<30),*rows[1:]])),
    'missing_target_rejected': rejected(lambda:a.compare_records([record],[],'missing')),
    'different_target_rejected': rejected(lambda:a.compare_records([record],[(record[0]^1,*record[1:])],'wrong')),
}
assert all(checks.values())
result = dict(status='PASS', schema='d2-q10-cross-compiler-controls-v2', checks=checks,
              source_sha256=a.sha(source), source_record=list(record), alternate_record=list(transformed),
              build=build, sources={p.name:a.sha(p) for p in (Path(__file__),HERE/'audit_v2.py',HERE/'replay.cpp')})
out = HERE/'controls-v2.json'
body = (json.dumps(result,indent=2)+'\n').encode()
if out.exists():
    assert out.read_bytes() == body
else:
    out.write_bytes(body)
print(json.dumps(dict(status='PASS',checks=len(checks),receipt=str(out),sha256=a.sha(out))))
