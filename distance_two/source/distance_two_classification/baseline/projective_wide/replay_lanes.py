"""Run laptop replays of indexed projective lanes, preserving their original task identity."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('snapshot', type=Path)
    p.add_argument('--sizes', nargs='+', choices=('light', 'medium', 'heavy'), required=True)
    p.add_argument('--workers', type=int, required=True)
    args = p.parse_args()
    src = args.snapshot.resolve()
    plan = json.loads((src / 'plan.json').read_bytes())
    assert args.workers > 0
    for size in args.sizes:
        for lane, d in plan['lanes'].items():
            if d['size'] != size:
                continue
            root = D2 / 'results'
            if d['site'] != 'laptop':
                root /= 'laptop'
            out = root / (src.name+'-'+lane)
            out.mkdir(parents=True, exist_ok=True)
            subprocess.run([sys.executable,'-B',str(src/'capture.py'),str(src/(lane+'.json')),
                            str(HERE/'build-local/raw-projective-wide'),str(out),'--workers',str(args.workers)], check=True)


if __name__ == '__main__':
    main()
