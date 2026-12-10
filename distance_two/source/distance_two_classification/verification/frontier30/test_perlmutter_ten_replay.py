"""Cross-compiler replay adapter controls on real masks around chunk boundaries."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from replay_ten_perlmutter import BASE, ROOT, PINS, atomic, read, sha

def main():
    positive = ROOT/"results/alternating10-length30-positives-base"
    catalog = ROOT/"verification/alternating_catalog10"
    with tempfile.TemporaryDirectory(dir=BASE) as scratch:
        root = Path(scratch)
        for path in [catalog/"source/hashes.npy",catalog/"source/invariant.h",catalog/"check_arrays.py",
                     BASE/"check_ten.cpp",BASE/"replay_ten_perlmutter.py"]:
            os.link(path,root/path.name)
        pos = read(positive/"positives.json")
        table = root/pos["file"]
        count = 8193
        with (positive/pos["file"]).open("rb") as f:
            original = f.read(count*52)
        minima = bytearray(3691560)
        for row in struct.iter_unpack("<IQ10I",original):
            minima[row[0]] = 30
        costs = root/"through30-minima-u8.bin"
        costs.write_bytes(minima)
        audit = root/"independent.json"
        cert = root/"certification.json"
        receipts = []
        for case in ("valid","order-across-chunks","physical-mask","catalog-key","truncated"):
            data = bytearray(original)
            if case == "order-across-chunks":
                i = 4096*52
                data[i-52:i],data[i:i+52] = data[i:i+52],data[i-52:i]
            elif case == "physical-mask":
                data[4096*52+15] |= 0x80
            elif case == "catalog-key":
                data[4096*52+4] ^= 1
            elif case == "truncated":
                data.pop()
            table.write_bytes(data)
            pos.update(records=count,file_sha256=sha(table))
            atomic(root/"positives.json",pos)
            atomic(audit,dict(status="PASS",physical_matrices=count,catalog_indices_and_hashes=count,old_ids=0,
                         positive_receipt_sha256=sha(root/"positives.json"),audit_sources={k:PINS[k] for k in ("check_ten.cpp","invariant.h")}))
            prefix = "control"
            evidence = {prefix+"/"+p.name:sha(p) for p in [table,audit,root/"positives.json"]}
            atomic(cert,dict(schema="d2-alternating10-through30-certification-v1",status="PASS",
                             sector_complete_through30=True,physical_scan_closure=dict(stages=3),maximum_input_length=30,
                             intrinsic_k=10,distance=2,N=11,w=11,alternating=True,minimized_costs=["n","N","w"],table=costs.name,
                             table_sha256=sha(costs),witnesses_and_prior_aliases=prefix,evidence=evidence,counts_by_minimum_n={"30":count},classes=count))
            manifest = root/"manifest.json"
            assets = list(PINS) + [table.name,audit.name,cert.name,costs.name,"positives.json","replay_ten_perlmutter.py"]
            atomic(manifest,{n:sha(root/n) for n in assets})
            report = root/(case+".result.json")
            run = subprocess.run([sys.executable,"-B",str(root/"replay_ten_perlmutter.py"),"run",str(root),sha(manifest),str(report),"--workers","2"],
                                 capture_output=True,text=True)
            if case == "valid":
                assert run.returncode == 0,run.stderr
                assert read(report)["physical_witnesses"] == count
            else:
                assert run.returncode != 0 and not report.exists()
                if case == "physical-mask":
                    assert "Row rank or mask" in run.stderr
            receipts.append(dict(case=case,expected_outcome_observed=True))
        atomic(BASE/"perlmutter-ten-replay-controls.json",dict(status="PASS",control_rows=count,controls=receipts,
               native_sources=PINS,adapter_sha256=sha(BASE/"replay_ten_perlmutter.py"),test_sha256=sha(Path(__file__))))
        print(json.dumps(receipts))
if __name__=="__main__":
    main()
