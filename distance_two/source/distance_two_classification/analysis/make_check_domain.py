"""Build a complete distance-two check domain from native exhaustive code censuses."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--native',type=Path,required=True)
parser.add_argument('--maximum-length',type=int,required=True)
parser.add_argument('--minimum-length',type=int,default=8)
parser.add_argument('--receipts',type=Path,required=True)
parser.add_argument('--base-domain',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
args.receipts.mkdir(parents=True,exist_ok=True)
base=json.loads(args.base_domain.read_text()) if args.base_domain else None
classes=base['check_spaces'].copy() if base else []
coverage=base['census'].copy() if base else []
start=base['maximum_length']+1 if base else args.minimum_length
if base and (base['minimum_length']!=args.minimum_length or start>args.maximum_length):
    raise ValueError('Base domain must end before the requested new cutoff and use the same lower cutoff')
current_native_hash=hashlib.sha256(args.native.read_bytes()).hexdigest()
native_hashes=base.get('native_sha256_by_length',{str(n):base['native_sha256'] for n in range(base['minimum_length'],start)}) if base else {}
for n in range(start,args.maximum_length+1):
    destination=args.receipts/f'check-spaces-n{n}.jsonl'
    log=destination.with_suffix('.log')
    if not destination.exists() or not destination.read_text().splitlines()[-1].startswith('{"kind":"complete"'):
        temporary=destination.with_suffix('.partial')
        with temporary.open('w') as output,log.open('w') as err:
            subprocess.run([str(args.native.resolve()),str(n),'8','1',str(max(3,n-11))],stdout=output,stderr=err,check=True)
        temporary.replace(destination)
    entries=[json.loads(line) for line in destination.read_text().splitlines()]
    assert entries[-1]['kind']=='complete' and entries[-1]['n']==n
    excluded=0
    counts=Counter()
    for entry in entries:
        if entry['kind']!='check_space':continue
        rows=entry['check_rows']
        syndromes=[sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)]
        assert 0 not in syndromes
        if len(set(syndromes))==n:
            excluded+=1
            continue
        key=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()[:16]
        counts[entry['r']]+=1
        classes.append(dict(id=f'n{n}-r{entry["r"]}-{key}',n=n,r=entry['r'],check_rows=rows))
    native_hashes[str(n)]=current_native_hash
    coverage.append(dict(n=n,griesmer_rank_ceiling=entries[-1]['griesmer_rank_ceiling'],exhaustive_census=[r for r in entries if r['kind']=='census'],excluded_distinct_syndrome_classes=excluded,retained_by_rank=dict(sorted(counts.items())),receipt=str(destination.resolve().relative_to(Path(__file__).resolve().parents[1])),receipt_sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))
result=dict(schema='d2-complete-check-domain-v1',minimum_length=args.minimum_length,maximum_length=args.maximum_length,proof='Every nonzero check has weight at least eight. Extend every triorthogonal check subspace by fibre splits, quotient by exact codeword-incidence graph equivalence, and continue until an empty rank or the Griesmer bound. Only full-support checks with a repeated syndrome can contribute distance two.',native_sha256=current_native_hash,native_sha256_by_length=native_hashes,census=coverage,check_spaces=classes)
args.output.write_text(json.dumps(result,indent=2)+'\n')
print(len(classes),'distance-two eligible check-space classes through',args.maximum_length)
