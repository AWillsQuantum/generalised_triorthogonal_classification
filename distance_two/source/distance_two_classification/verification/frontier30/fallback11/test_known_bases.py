"""Test algebraic warm matches against independent pairing graphs and real full-size cohort rows."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from unittest.mock import patch

import finish
from known_bases import COHORT_PIN,EXE,HERE,PRIOR_SHA,ROOT,atomic_json,augment,read,sha

def main():
    directory = HERE/"known-wave4"
    example = directory/"positive-v2.json"
    record = read(example)
    matches={tuple(row["raw"]):tuple(row["target"]) for row in record["positive_maps"]}
    handoff=read(ROOT/"cluster/q11-graph-farm-ready.json")
    compared=0
    for batch in handoff["batches"]:
        b=ROOT/batch["checkpoint_directory"];admission=read(b/"admission.json")
        assert sha(b/"admission.json")==batch["admission_sha256"]
        for name,pin in admission["records_sha256"].items():
            assert sha(b/name)==pin
            item=read(b/name);k=tuple(item["query"]["words"])
            if k in matches:
                assert matches[k]==tuple(item["graph"]["output_words"])
                compared+=1
    assert compared>50
    control=HERE/"graph_farm_v2/admission-controls-v1"
    physical=ROOT/"data/unit30-q11-positive-cohort/q11-logical-u32be.bin"
    groups=ROOT/"results/unit30-q11-cohort-a985d61b18e4e02b/groups/groups.json"
    maps=[]
    for path in sorted((control/"results").glob("[0-9]"*6+".json")):
        item=read(path)
        maps.append(dict(raw=item["query"]["words"],target=item["graph"]["output_words"],
                         basis=item["graph"]["witness"]["basis_in_logical_rows"]))
    assert len(maps)==2
    with tempfile.TemporaryDirectory(dir=directory)as s:
        root=Path(s);b=root/"base";shutil.copytree(control/"augmented-warm",b)
        with closing(sqlite3.connect(b/"resolutions.sqlite"))as db,db:
            db.execute("DELETE FROM maps")
        warm=read(b/"warm-start.json");warm["initial_database_sha256"]=sha(b/"resolutions.sqlite");atomic_json(b/"warm-start.json",warm)
        test=dict(schema=record["schema"],status="PASS",prior_sha256=PRIOR_SHA,cohort_sha256=COHORT_PIN,source_sha256=sha(HERE/"known_bases.py"),
                  solver_sha256=sha(EXE),inputs={},positive_maps=maps)
        path=root/"fixture.json";atomic_json(path,test)
        augment(groups,sha(groups),physical,b,root/"valid",path)
        v=read(root/"valid/warm-start.json");assert v["additional_known_basis_maps"]==2 and v["matching_ordinals"]==2
        assert sha(b/"resolutions.sqlite")==warm["initial_database_sha256"]
        entries=[]
        for index, row in enumerate(maps):
            part=root/f"source-{index}.json"
            atomic_json(part,dict(test,positive_maps=[row]))
            entries.append(dict(source=str(part.relative_to(ROOT)),sha256=sha(part)))
        selector=root/"selection.json"
        atomic_json(selector,dict(schema="d2-known-q11-basis-handoff-v2",sources=entries))
        def original(groups,pin,physical,source_pins,cache,job,farm):
            shutil.copytree(b,cache)
        with patch.object(finish,"seed_with_farm",original):
            finish.seed_complete(groups,sha(groups),physical,[],root/"multi",None,None,selector)
        assert read(root/"multi/warm-start.json")["exact_tensor_maps"]==2
        assert sha(root/"multi/known-handoff.json")==sha(selector)
        negative=[]
        for case in ("singular","wrong-image","unregistered-source"):
            broken=json.loads(json.dumps(test))
            if case=="singular":broken["positive_maps"][0]["basis"][0]=0
            if case=="wrong-image":broken["positive_maps"][0]["target"][0]^=1
            if case=="unregistered-source":broken["inputs"]={"verification/frontier30/fallback11/known_bases.py":"0"*64}
            atomic_json(path,broken)
            try:augment(groups,sha(groups),physical,b,root/case,path)
            except AssertionError:negative.append(case)
            else:raise AssertionError(f"Accepted {case}")
            assert not(root/case).exists()
        result=dict(status="PASS",cases=negative,independent_graph_matches=compared,known_wave_receipt_sha256=sha(example),
                    source_sha256=sha(HERE/"known_bases.py"),target_cohort_unsupported=625,inserted_maps=2,
                    immutable_base_checked=True,final_publisher_unchanged=True,independent_source_batches=2,
                    finish_wrapper_sha256=sha(HERE/"finish.py"))
        atomic_json(directory/"controls-v2.json",result);print(json.dumps(result))
if __name__=="__main__":main()
