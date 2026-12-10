"""Check q11 fallback IDs against the original pairing graph on physical matrices and basis changes."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import time


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def moments(rows):
    value = 0
    shift = 0
    for i,row in enumerate(rows):
        values = [row, *(row & v for v in rows[:i]),
                  *(row & rows[j] & rows[k] for j in range(i) for k in range(j+1,i))]
        for term in values:
            value |= (term.bit_count() % 2) << shift
            shift += 1
    return [value >> (64*i) & ((1<<64)-1) for i in range(4)]


def main():
    package, output = map(Path,sys.argv[1:])
    pins = json.loads((package/"manifest.json").read_bytes())
    assert __debug__ and all(sha(package/n)==h for n,h in pins.items())
    assert sha(package/"tensor-worker-length31")==json.loads((package/"tensor-worker-length31.build.json").read_bytes())["binary_sha256"]
    samples = json.loads((package/"samples.json").read_bytes())
    def check(arg):
        sample, changed = arg
        idx, rows = sample["ordinal"], sample["logical_rows"].copy()
        if changed:
            rng = random.Random(153145+idx)
            for _ in range(70):
                a,b = rng.sample(range(11),2)
                rows[a] ^= rows[b]
        start = time.monotonic()
        outcome = json.loads(subprocess.check_output([str(package/"tensor-worker-length31"),"--witness","11",*map(str,rows)],
                                                     text=True,timeout=280))
        basis = outcome["witness"]["basis_in_logical_rows"]
        labels = [0]
        for row in rows: labels.extend([row^v for v in labels])
        coords = [0]
        for b in basis: coords.extend([b^v for v in coords])
        assert len(set(coords))==2048 and all(0<v<2048 for v in basis)
        assert outcome["intrinsic_k"]==11 and outcome["canonicalization"]=="pairing-product-graph-v1"
        assert moments([labels[b] for b in basis])==outcome["output_words"]==sample["expected_words"]
        return dict(physical_index=idx,basis_changed=changed,physical_rows=rows,basis=basis,
                    canonical_words=outcome["output_words"],seconds=time.monotonic()-start)
    with ThreadPoolExecutor(max_workers=10) as pool:
        results=list(pool.map(check,[(s,c) for s in samples for c in (False,True)]))
    report=dict(status="PASS",scope="Original q11 pairing-product graph and physical basis replay on a finite independent control",
                source_sha256=sha(package/"manifest.json"),tests=results)
    output.parent.mkdir(exist_ok=True,parents=True)
    temp=output.with_suffix(".tmp")
    temp.write_text(json.dumps(report,indent=2)+"\n")
    temp.replace(output)
    print(len(results),"physical graph checks passed",flush=True)


if __name__=="__main__":
    main()
