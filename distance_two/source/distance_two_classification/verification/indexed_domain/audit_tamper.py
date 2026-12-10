"""Adversarial publication pins, auxiliary SQL columns and replica key order."""
import importlib.util
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

from audit import D2,HERE,SOURCE,domain,sha
spec=importlib.util.spec_from_file_location('indexed_coverage_under_test',SOURCE/'coverage.py')
coverage=importlib.util.module_from_spec(spec);spec.loader.exec_module(coverage)


def rejected(function):
    try:function()
    except (ValueError,AssertionError):return
    raise AssertionError('Corruption was accepted')


def rebound(directory,name,database):
    path=directory/name;value=json.loads(path.read_text());value['database_sha256']=sha(directory/database)
    path.write_text(json.dumps(value,indent=2)+'\n')


def reversed_objects(value):
    if isinstance(value,dict):return {key:reversed_objects(value[key]) for key in reversed(value)}
    if isinstance(value,list):return [reversed_objects(v) for v in value]
    return value


def main():
    started=time.monotonic();index=SOURCE/'validation29';proofs=SOURCE/'proofs29';pin=sha(index/'index.json');proofpin=sha(proofs/'index.json')
    cases=[]
    with tempfile.TemporaryDirectory(prefix='tamper-',dir=HERE) as td:
        base=Path(td)
        for field,expression in [('n','n+1'),('r','r+1'),('check_id',"check_id || '-changed'"),('length_ordinal','length_ordinal+10000')]:
            copy=base/field;shutil.copytree(index,copy)
            connection=sqlite3.connect(copy/'domain.sqlite');connection.execute(f'UPDATE checks SET {field}={expression} WHERE ordinal=0');connection.commit();connection.close();rebound(copy,'index.json','domain.sqlite')
            rejected(lambda:domain.Domain(copy,expected_index_manifest_sha256=pin))
            def verify():
                with domain.Domain(copy) as d:d.verify()
            rejected(verify);cases.append('coherent-auxiliary-'+field)
        copy=base/'mask';shutil.copytree(proofs,copy)
        connection=sqlite3.connect(copy/'proofs.sqlite');connection.execute('UPDATE proofs SET retained_mask=0 WHERE ordinal=(SELECT MIN(ordinal) FROM proofs WHERE retained_mask>0)');connection.commit();connection.close();rebound(copy,'index.json','proofs.sqlite')
        rejected(lambda:coverage.merge(index,copy,[],base/'bad-merge',expected_index_manifest_sha256=pin,expected_proof_manifest_sha256=proofpin));cases.append('coherently-rebound-exclusion-mask-rejected-by-pin')
        rejected(lambda:coverage.merge(index,proofs,[],base/'unpinned'));cases.append('missing-publication-pins-rejected')
        with sqlite3.connect(SOURCE/'coverage29-pinned/merge.sqlite') as connection:
            name=connection.execute('SELECT receipts.path FROM receipts JOIN completed USING(task_index) WHERE completed.candidates>0 LIMIT 1').fetchone()[0]
        original=json.loads(Path(name).read_text());a=base/'receipts-a';b=base/'receipts-b';a.mkdir();b.mkdir()
        name=Path(name).name;(a/name).write_text(json.dumps(original,indent=2)+'\n')
        reordered={key:(reversed_objects(value) if key in ('inputs','census','candidates') else value) for key,value in original.items()}
        (b/name).write_text(json.dumps(reordered,indent=2)+'\n')
        first=coverage.merge(index,proofs,[a],base/'single',expected_index_manifest_sha256=pin,expected_proof_manifest_sha256=proofpin)
        second=coverage.merge(index,proofs,[a,b],base/'replica',expected_index_manifest_sha256=pin,expected_proof_manifest_sha256=proofpin)
        assert first['coverage']==second['coverage'] and first['protocols_sha256']==second['protocols_sha256']
        cases.append('reordered-json-object-replica-equal')
        changed=json.loads(json.dumps(original));changed['candidates'][0]['w']+=1;(b/name).write_text(json.dumps(changed,indent=2)+'\n')
        rejected(lambda:coverage.merge(index,proofs,[a,b],base/'unequal',expected_index_manifest_sha256=pin,expected_proof_manifest_sha256=proofpin));cases.append('changed-scientific-replica-rejected')
    result=dict(status='PASS',source_sha256=sha(Path(__file__)),implementation={name:sha(SOURCE/name) for name in ('domain.py','proofs.py','coverage.py','json_stream.py')},
                pinned_index_sha256=pin,pinned_proof_sha256=proofpin,cases=cases,elapsed_seconds=time.monotonic()-started)
    out=HERE/'tamper-audit.json';assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
