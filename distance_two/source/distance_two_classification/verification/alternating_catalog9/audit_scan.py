"""Replay the entire length-28 nine-row raw stream using independent bilinear-rank code."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from functools import reduce
import hashlib
import json
from operator import xor
from pathlib import Path
import random
import subprocess
import sys

from controls import D2, HERE, TARGETS, changed, sha
from scan_buckets import PROOF, RAW, scan


def read(path):
    return json.loads(path.read_bytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args();assert __debug__ and not args.output.exists() and args.workers>0
    archive=D2/'results/engaging/projective-ranges-9ff980ec315f544b-n28-q9'
    proof=archive/'q09-ledger.proof.json';raw=archive/'q09-raw.jsonl'
    assert sha(proof)==PROOF and read(proof)['raw_sha256']==RAW
    packet='catalog9-c12b1573c5b72286'
    remote=D2/'results/engaging'/packet/'scan.json';first=read(remote)
    assert first['status']=='PASS' and first['total_hits']==0 and first['proof_sha256']==PROOF
    assert sha(remote.parent/'scan-ranks')==first['binary_sha256']
    src=D2/'staging'/packet
    assert sha(src/'manifest.json')==first['catalog_source_manifest_sha256']
    for name,digest in read(src/'manifest.json').items():assert sha(src/name)==digest
    assert sha(HERE/'controls.json')==first['controls_sha256']
    totals=Counter();proof_entries=read(proof)['execution_provenance']['bucket_receipts']
    assert len(first['buckets'])==len(proof_entries)==64
    for i,(b,entry) in enumerate(zip(first['buckets'],proof_entries,strict=True)):
        location=archive/entry['file'];data=read(location)
        assert b['bucket']==data['bucket']==i and b['receipt_sha256']==sha(location)==entry['sha256']
        assert b['flags_sha256']==data['output_sha256']==sha(location.with_name(f'bucket-{i:03}-unique.jsonl'))
        assert b['flags']==data['projective_orbits'] and b['mass']==data['projective_mass'] and not b['hits']
        totals.update({int(k):v for k,v in b['intrinsic_dimensions'].items()})
    controls=read(HERE/'controls.json');catalog=read(HERE/'universe.json')
    assert controls['catalog_sha256']==sha(HERE/'universe.json') and controls['targets']==TARGETS
    exe=HERE/'check-spectra';spectra=controls['spectra'];rng=random.Random(20261209)
    fixtures=[];expected={}
    for row in catalog['records']:
        tag=row['catalog_entry'];pro=row['protocol'];basis=changed(9,rng)
        fixtures.append([reduce(xor,(x for j,x in enumerate(pro['logical_rows']) if y>>j&1),0) for y in basis])
        mask=sum(1<<j for j,t in enumerate(TARGETS) if tag in controls['classes_with_identical_spectrum'][str(t)])
        if mask:expected[len(fixtures)-1]=mask
    assert scan(exe,spectra,fixtures)==expected
    dims=Counter();mass=0;count=0;h=hashlib.sha256();pending=set();processed=0;finished=False
    def collect(futures):
        total=0
        for f in futures:
            length,hits=f.result();assert not hits,hits;total+=length
        return total
    def work(rows):
        return len(rows),scan(exe,spectra,rows)
    with ThreadPoolExecutor(max_workers=args.workers) as pool, raw.open('rb') as stream:
        batch=[]
        for line in stream:
            assert not finished;h.update(line);r=json.loads(line)
            if r['kind']=='projective_census':
                assert count==r['nonzero_representatives'] and mass==r['weighted_nonzero']
                finished=True;continue
            assert r['kind']=='raw_candidate' and (r['n'],r['r'],r['k'])==(28,1,9)
            assert r['check_rows']==[(1<<28)-1] and r['d_Z']==2 and r['error_coefficient']==378
            assert len(r['logical_rows'])==9 and r['orbit_size']>0
            dims[r['intrinsic_k']]+=1;count+=1;mass+=r['orbit_size']
            # Test every matrix, including radical-degenerate cases, independently of its stored label.
            batch.append(r['logical_rows'])
            if len(batch)==4096:
                pending.add(pool.submit(work,batch));batch=[]
                if len(pending)>=2*args.workers:
                    done,pending=wait(pending,return_when=FIRST_COMPLETED)
                    processed+=collect(done)
        if batch:pending.add(pool.submit(work,batch))
        processed+=collect(pending)
    assert finished and dims==totals and count==processed==first['records']==1399700 and h.hexdigest()==RAW
    assert mass==read(proof)['projective_mass']
    result=dict(status='PASS',schema='d2-targeted-q9-independent-raw-scan-v1',physical_matrices=count,
                intrinsic_dimension_counts=dims,matched_targets=[],targets=TARGETS,alternate_basis_controls=len(fixtures),
                mass=mass,raw_sha256=RAW,proof_sha256=PROOF,cluster_scan_sha256=sha(remote),
                catalog_sha256=sha(HERE/'universe.json'),control_sha256=sha(HERE/'controls.json'),
                source_sha256=sha(Path(__file__)),scanner_sha256=sha(exe),scanner_source_sha256=sha(HERE/'check_spectra.cpp'))
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(count,dict(sorted(dims.items())),flush=True)


if __name__=='__main__':main()
