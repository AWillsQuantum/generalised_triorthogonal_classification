"""Audit completed unit-check levels in fetched cache directories, read-only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directories',type=Path,nargs='+',help='Unit cache, raw-cache, or fetched campaign directories')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():
        p.error('Use a new output filename; existing audit evidence is not overwritten')
    receipts=set()
    for directory in args.directories:
        if not directory.is_dir():p.error('Missing fetched directory: '+str(directory))
        for path in directory.rglob('q*.receipt.json'):
            data=json.loads(path.read_text())
            inputs=data.get('inputs',{})
            n=inputs.get('n')
            if n in (26,28) and inputs.get('r')==1 and inputs.get('check_rows')==[(1<<n)-1]:
                receipts.add(path.resolve())
    if not receipts:p.error('No completed n26/n28 unit-check level receipts found')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    command=[sys.executable,str(HERE/'audit.py'),*map(str,sorted(receipts)),
             '--output',str(args.output)]
    subprocess.run(command,check=True)
    result=json.loads(args.output.read_text())
    result['cache_directory_scan']=dict(
        directories=[str(path.resolve()) for path in args.directories],
        completed_unit_level_receipts=len(receipts),
        scanner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    args.output.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
