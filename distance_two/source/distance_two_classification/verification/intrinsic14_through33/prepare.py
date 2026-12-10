"""Pack only the full-intrinsic physical flags and prior output representatives."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECORD = struct.Struct(">15I")
PROOF = "8e927ef8d6df2763c0d9a39094853f07c0368d07004eec93b3774fe6c0296597"
PRIOR = "67ca69c0cad935fa98e7d8d74f48267eeaa62e078f3b4abd45be935d77ecc934"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.mkdir()
    parent = ROOT/"results/unit32-q15-projective-anchor"
    raw = parent/"q14-raw.jsonl"
    proof_path = parent/"q14-ledger.proof.json"
    prior = ROOT/"results/sector-q14-through31.json"
    assert __debug__ and sha(proof_path) == PROOF and sha(prior) == PRIOR
    proof = json.loads(proof_path.read_bytes())
    assert (proof["n"], proof["k"]) == (32,14)
    parts = {}
    def write(tag, records, n):
        assert records
        path = args.output/(tag+".bin")
        path.write_bytes(b"".join(records))
        parts[path.name] = dict(n=n, records=len(records), sha256=sha(path))

    digest = hashlib.sha256()
    count = weight = 0
    histogram = Counter()
    rows = []
    footer = None
    with raw.open("rb") as f:
        for line in f:
            digest.update(line)
            v = json.loads(line)
            assert footer is None
            if v["kind"] == "projective_census":
                footer = v
                continue
            assert v["kind"] == "raw_candidate" and (v["n"],v["k"],v["r"],v["d_Z"]) == (32,14,1,2)
            assert v["check_rows"] == [2**32-1] and len(v["logical_rows"]) == 14
            q = v["intrinsic_k"]
            assert 0 < q <= 14
            histogram[q] += 1
            if q == 14:
                rows.append(RECORD.pack(count, *v["logical_rows"]))
                if len(rows) == 2048:
                    write(f"k14-{len(parts):04d}", rows, 32)
                    rows.clear()
            count += 1
            weight += v["orbit_size"]
    if rows: write(f"k14-{len(parts):04d}", rows, 32)
    assert digest.hexdigest() == proof["raw_sha256"] and footer == proof["census"]
    assert count == footer["nonzero_representatives"] and weight == footer["weighted_nonzero"]
    previous = json.loads(prior.read_bytes())
    assert previous["sector_complete"] and previous["intrinsic_dimension"] == 14 and len(previous["frontier"]) == 426
    rows = []
    for i, v in enumerate(previous["frontier"]):
        assert (v["n"],v["N"],v["w"]) == (30,15,15)
        logical = [int(s[::-1],2) for s in v["generator_matrix_rows"]]
        assert len(logical) == 15 and logical.pop() == 2**30-1
        rows.append(RECORD.pack(i,*logical))
    write("prior", rows, 30)
    manifest = dict(schema="d2-intrinsic14-normalization-input-v1", parts=parts,
                    physical_count=count, intrinsic_counts=histogram, producer_sha256=PROOF,
                    raw_sha256=proof["raw_sha256"], prior_sha256=PRIOR, source_sha256=sha(Path(__file__)))
    (args.output/"inputs.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
    print(count, histogram, len(parts), flush=True)


if __name__ == "__main__":
    main()
