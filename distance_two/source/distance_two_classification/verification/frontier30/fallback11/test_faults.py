"""Reject altered ordinals, physical maps, and a coherently relabelled GQ11 anchor."""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from resolve import BASIS, HERE, WORDS, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    group=a.control/"groups/groups.json"
    src=a.control/"resolved"
    results=[]
    for name in ("missing_ordinal","singular_map","false_canonical_anchor"):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            root=Path(tmp)
            cache=root/"maps"
            shutil.copytree(src,cache)
            db=sqlite3.connect(cache/"resolutions.sqlite")
            i,w=db.execute("SELECT ordinal,raw FROM occurrences ORDER BY ordinal LIMIT 1").fetchone()
            if name=="missing_ordinal":
                db.execute("DELETE FROM occurrences WHERE ordinal=?",(i,))
            elif name=="singular_map":
                db.execute("UPDATE maps SET basis=? WHERE raw=?",(BASIS.pack(*([1]*11)),w))
            else:
                current=db.execute("SELECT canonical FROM maps WHERE raw=?",(w,)).fetchone()[0]
                assert current!=w
                db.execute("UPDATE maps SET canonical=?,basis=? WHERE raw=?",
                           (w,BASIS.pack(*(1<<j for j in range(11))),w))
                forged=dict(canonicalization="pairing-product-graph-v1",output_words=WORDS.unpack(w))
                db.execute("INSERT INTO anchors VALUES(?,?,?)",(w,i,json.dumps(forged)))
            db.commit()
            db.close()
            dest=root/"output"
            test=subprocess.run([sys.executable,"-B",str(HERE/"publish.py"),"--groups",str(group),
                                 "--expected-sha256",sha(group),str(a.control/"physical.bin"),str(cache),str(dest)],
                                text=True,capture_output=True)
            assert test.returncode!=0 and "AssertionError" in test.stderr and not dest.exists(),test.stderr
            results.append(dict(case=name,failed_assertion=test.stderr.splitlines()[-3].strip()))
    a.output.write_text(json.dumps(dict(status="PASS",controls=results,control_group_sha256=sha(group),
                    verifier_sha256=sha(HERE/"publish.py"),test_source_sha256=sha(Path(__file__))),indent=2)+"\n")


if __name__=="__main__":
    main()
