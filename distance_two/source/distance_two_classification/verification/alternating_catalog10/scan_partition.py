"""Scan a declared set of disjoint canonical parent parts with the reviewed normal-orbit worker."""
import argparse
import fcntl
import json
from pathlib import Path
import subprocess
import sys

from scan_restrictions import sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("package","inputs","output"):
        p.add_argument(name,type=Path)
    p.add_argument("lane",type=int)
    a=p.parse_args()
    package=a.package.resolve()
    plan_path=package/"plan.json"
    plan=json.loads(plan_path.read_bytes())
    assert __debug__ and package.name=="ten-parts-"+sha(plan_path)[:16]
    assert plan["site"] in {"engaging","perlmutter"} and 0<=a.lane<len(plan["lanes"])
    for name,pin in plan["files"].items():
        assert sha(package/name)==pin
    partition_file=a.inputs/"partition.json"
    assert sha(partition_file)==plan["partition_sha256"]
    inventory=json.loads(partition_file.read_bytes())
    target=json.loads((package/"targets.json").read_bytes())
    assert target["targets_sha256"]==sha(package/"targets.bin")
    for index in plan["lanes"][a.lane]:
        part=inventory["parts"][index]
        parents=a.inputs/part["name"]
        assert sha(parents)==part["physical_sha256"] and parents.stat().st_size==44*part["parents"]
        work=(a.output/f"part-{index:05d}").resolve()
        if not part["parents"]:
            raise ValueError("Empty parts must be omitted from array")
        work.mkdir(exist_ok=True,parents=True)
        with (work/"part.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            prepared=work/"input"
            prepared.mkdir(exist_ok=True)
            links={name:package/name for name in plan["files"]}
            links["parents-u32be.bin"]=parents.resolve()
            for name,source in links.items():
                alias=prepared/name
                if not alias.exists():alias.symlink_to(source)
                assert alias.resolve()==source
            files=dict(plan["files"])
            files["parents-u32be.bin"]=part["physical_sha256"]
            spec=dict(site=plan["site"],n=30,parents=part["parents"],first=0,end=part["parents"],block=plan["block"],
                      scope="Selected disjoint projected parents of the bound compact source",
                      four_word_selection=True,parent_normal_orbits=True,save_all_hashes=False,
                      bounds_sha256=target["bounds_sha256"],files=files,partition_sha256=plan["partition_sha256"],
                      part=index,plan_sha256=sha(plan_path))
            manifest=prepared/"manifest.json"
            blob=(json.dumps(spec,sort_keys=True)+"\n").encode()
            if manifest.exists():assert manifest.read_bytes()==blob
            else:
                temp=manifest.with_suffix(".tmp")
                temp.write_bytes(blob)
                temp.replace(manifest)
            subprocess.run([sys.executable,"-B",str(package/"scan_restrictions.py"),str(prepared),
                            str(work/"scan"),"--workers",str(plan["workers"])],check=True)
            search=work/"scan/search.json"
            proof=json.loads(search.read_bytes())
            assert proof["status"]=="PASS" and proof["sample"]==part["parents"] and proof["hyperplanes"]==2047*part["parents"]
            assert proof["parent_normal_orbits"] and proof["identity"]["package_sha256"]==sha(manifest)
            receipt=dict(part=index,plan_sha256=sha(plan_path),partition_sha256=plan["partition_sha256"],
                         physical_sha256=part["physical_sha256"],search_sha256=sha(search),parents=proof["sample"],
                         hits=proof["resolved"],target_sha256=target["targets_sha256"])
            tmp=work/"complete.tmp";tmp.write_text(json.dumps(receipt,sort_keys=True)+"\n");tmp.replace(work/"complete.json")


if __name__=="__main__":
    main()
