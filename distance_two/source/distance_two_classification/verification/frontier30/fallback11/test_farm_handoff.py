"""Verify the optional full-domain warm-start handoff against two known Perlmutter graphs."""
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import finish
from graph_farm_v2.admit import checked_maps, packed

def main():
    base = finish.HERE/"graph_farm_v2/admission-controls-v1"
    groups = finish.ROOT/"results/unit30-q11-cohort-a985d61b18e4e02b/groups/groups.json"
    physical = finish.ROOT/"data/unit30-q11-positive-cohort/q11-logical-u32be.bin"
    pin = finish.sha(base/"package/manifest.json")
    name = "q11-graph-farm-v2-"+pin[:16]
    def original(groups,gpin,physical,prior,cache,job):
        shutil.copytree(base/"empty-warm",cache)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        root = Path(tmp)
        (root/"cluster").mkdir()
        (root/"staging").mkdir()
        (root/"staging"/name).symlink_to(base/"package",target_is_directory=True)
        results = root/"returned"
        shutil.copytree(base/"results",results)
        _,evidence=checked_maps(base/"package",pin,results)
        (results/"admission.json").write_bytes(packed(evidence))
        reg = root/"cluster"/(name+"-regular.json")
        reg.write_text(json.dumps(dict(schema="d2-q11-positive-graph-farm-submission-v2",cluster="perlmutter",
                                 job_id=100,snapshot=name,manifest_sha256=pin)))
        (root/"cluster/submission-perlmutter-100.json").write_text(json.dumps(dict(snapshot=name,job_id=100)))
        batch = dict(stage=name,manifest_sha256=pin,registration_sha256=finish.sha(reg),
                     checkpoint_directory="returned",admission_sha256=finish.sha(results/"admission.json"))
        handoff = root/"handoff.json"
        receipt = {}
        with patch.object(finish,"ROOT",root),patch.object(finish,"seed_available",original):
            for case in ["absent","valid","wrong-registration","wrong-admission"]:
                if case != "absent":
                    b=dict(batch)
                    if case == "wrong-registration":b["registration_sha256"]="0"*64
                    if case == "wrong-admission":b["admission_sha256"]="1"*64
                    handoff.write_text(json.dumps(dict(schema="d2-q11-farm-positive-handoff-v1",batches=[b])))
                dest=root/case
                try:
                    finish.seed_with_farm(groups,finish.sha(groups),physical,[],dest,None,handoff)
                except AssertionError:
                    assert case.startswith("wrong-") and not dest.exists()
                else:
                    assert case in ["absent","valid"]
                    n=finish.read(dest/"warm-start.json")["exact_tensor_maps"]
                    assert n==(0 if case=="absent" else 2)
                    if n:
                        assert (dest/"farm-handoff.json").read_bytes()==handoff.read_bytes()
                receipt[case]="PASS"
        (base/"watcher-handoff-controls.json").write_text(json.dumps(dict(controls=receipt,real_maps=2,unsupported_ordinals=625,
             watcher_sha256=finish.sha(finish.HERE/"finish.py"),importer_sha256=finish.FARM_IMPORTER_PIN),indent=2)+"\n")
        print(receipt)
if __name__=="__main__":
    main()
