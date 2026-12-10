"""Audit whole-parent pruning on complete length-26/28 sources and the length-30 pilot."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import random
import struct
import subprocess
import time

from check_arrays import HERE, sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args=parser.parse_args()
    assert __debug__
    args.output.mkdir()
    root=HERE.parents[1]/'results'
    reference=root/'restriction10-selected26'
    original=HERE/'hyperplane-build/restrict-selected'
    source=HERE/'prefilter_parents.cpp'
    native=HERE/'hyperplane-build/prefilter-parents'
    subprocess.run(['c++','-std=c++20','-O3',str(source),'-o',str(native)],check=True)
    inputs={26:root/'restriction10-control26',28:root/'restriction10-selected28',30:root/'restriction10-physical30-pilot-parents'}
    rng=random.Random(3835134)
    report={}
    for n,folder in inputs.items():
        raw=folder/'parents-u32be.bin'
        descriptor=(reference/'audit.json') if n==26 else (folder/'sample.json')
        meta=json.loads(descriptor.read_bytes())
        assert sha(raw)==meta['parents_sha256'] and meta['status']=='PASS' and meta['n']==n
        survivors=args.output/f'kept{n}-u32be.bin'
        decisions=args.output/f'decisions{n}-u8.bin'
        start=time.monotonic()
        counts=list(map(int,subprocess.check_output([str(native),str(n),str(raw),str(survivors),str(decisions)],text=True).split()))
        elapsed=time.monotonic()-start
        categories=decisions.read_bytes()
        assert counts==[categories.count(i) for i in (0,1,2)] and sum(counts)==meta['parents']
        assert survivors.stat().st_size==44*(counts[1]+counts[2])
        records=raw.read_bytes()
        assert len(records)==44*sum(counts)
        assert b''.join(records[44*i:44*(i+1)] for i,v in enumerate(categories) if v)==survivors.read_bytes()
        samples=[]
        for decision in (0,1,2):
            eligible=[i for i,v in enumerate(categories) if v==decision]
            samples.extend(rng.sample(eligible,min(12,len(eligible))))
        fours=[sum(1<<j for j in positions) for positions in combinations(range(n),4)]
        for i in samples:
            rows=struct.unpack_from('>11I',records,44*i)
            physical={0,(1<<n)-1}
            for row in rows:physical|={v^row for v in physical}
            assert len(physical)==4096
            first=any(y.bit_count()==4 for y in physical)
            second=any(all((r&y).bit_count()%2==0 for r in rows) for y in fours)
            assert categories[i]==(1 if first else 0 if second else 2)
        excluded=[i for i,v in enumerate(categories) if not v]
        baseline_ids=excluded if n==26 else sorted(rng.sample(excluded,min(64,len(excluded))))
        check=args.output/f'excluded-check{n}-u32be.bin'
        check.write_bytes(b''.join(records[44*i:44*(i+1)] for i in baseline_ids))
        args_native=[str(original),str(n),str(check),'0',str(len(baseline_ids)),str(inputs[26]/'targets.bin'),
                     str(args.output/f'check-{n}.txt'),'-']
        totals=list(map(int,subprocess.check_output(args_native,text=True).split()))
        assert totals[0]==len(baseline_ids) and totals[1]==len(baseline_ids)*2047 and totals[3:]==[0,0,0]
        report[n]=dict(parents=sum(counts),entirely_excluded=counts[0],contains_weight_four=counts[1],
                       neither_parent_nor_dual_contains_four=counts[2],direct_physical_checks=len(samples),
                       reference_parent_checks=len(baseline_ids),reference_normals=totals[1],reference_projective=totals[2],
                       descriptor_sha256=sha(descriptor),source_parent_sha256=sha(raw),kept_parent_sha256=sha(survivors),
                       decisions_sha256=sha(decisions),checked_excluded_sha256=sha(check),native_seconds=elapsed)
    summary=dict(status='PASS',lengths=report,native_sha256=sha(native),native_source_sha256=sha(source),
                 selector_sha256=sha(original),driver_sha256=sha(Path(__file__)))
    (args.output/'audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    print({n:(v['entirely_excluded'],v['parents']) for n,v in report.items()},flush=True)


if __name__=='__main__':main()
