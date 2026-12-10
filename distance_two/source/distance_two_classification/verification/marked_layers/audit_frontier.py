"""Independent hostile fixture driver for the isolated marked-layer prototype."""
import hashlib
import json
from pathlib import Path
import random
import subprocess
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    started=time.monotonic()
    frontier_path=ROOT/'results/frontier-through25.json'
    binary=ROOT/'baseline/marked_layers/audit-layers'
    frontier=json.loads(frontier_path.read_text())
    rng=random.Random(20261215)
    lines=[]
    for row in frontier['protocols']:
        n,k,r=(row[field] for field in ('n','k','r'))
        full=[int(s[::-1],2) for s in row['generator_matrix_rows']]
        logical,checks=full[:k],full[k:]
        lines.append(' '.join(map(str,[n,r,k,*checks,*logical])))
        checks=checks[:];logical=logical[:]
        # Alter both bases, add checks to logical rows, and permute coordinates.
        for _ in range(20*(r+k)):
            if r>=2:
                a,b=rng.sample(range(r),2);checks[a]^=checks[b]
            if k>=2:
                a,b=rng.sample(range(k),2);logical[a]^=logical[b]
            logical[rng.randrange(k)]^=checks[rng.randrange(r)]
        permutation=list(range(n));rng.shuffle(permutation)
        def permute(value):
            return sum(((value>>j)&1)<<permutation[j] for j in range(n))
        checks=list(map(permute,checks));logical=list(map(permute,logical))
        lines.append(' '.join(map(str,[n,r,k,*checks,*logical])))
    completed=subprocess.run([str(binary),'records'],input='\n'.join(lines)+'\n',
                             text=True,capture_output=True,check=True)
    records=[json.loads(line) for line in completed.stdout.splitlines()]
    assert len(records)==2*len(frontier['protocols'])
    old_to_new={};new_to_old={}
    for index in range(0,len(records),2):
        original,changed=records[index:index+2]
        for field in ('full_key','layers_key','group_order','selected_word_vertices','selected_incidence_edges'):
            assert original[field]==changed[field],(index,field)
        old,new=tuple(original['full_key']),tuple(original['layers_key'])
        assert old_to_new.setdefault(old,new)==new
        assert new_to_old.setdefault(new,old)==old
    result=dict(schema='d2-independent-marked-layers-frontier-audit-v1',status='PASS',
                physical_flags=len(frontier['protocols']),
                transformed_flags=len(frontier['protocols']),
                distinct_marked_classes=len(old_to_new),
                original_word_vertices=sum(row['full_word_vertices'] for row in records[::2]),
                selected_word_vertices=sum(row['selected_word_vertices'] for row in records[::2]),
                binary_sha256=digest(binary),frontier_sha256=digest(frontier_path),
                source_sha256=digest(Path(__file__)),
                elapsed_seconds=time.monotonic()-started)
    (HERE/'frontier-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
