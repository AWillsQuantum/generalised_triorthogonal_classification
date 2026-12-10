"""Independent parser boundaries and indexed global task identity checks."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
SOURCE=D2/'baseline/indexed_domain'
sys.path.insert(0,str(SOURCE))
import domain
import json_stream


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_events(value):
    events=[]
    for key,item in value.items():
        if isinstance(item,list):
            events.extend(('item',key,v) for v in item);events.append(('end',key,len(item)))
        else:events.append(('value',key,item))
    return events


def parser_cases(directory):
    rng=random.Random(310328);valid=invalid=0
    objects=[{}, {'a':[]}, {'a':[1,12,123456789012345678901234567890,-123456789,1e30,1e-30,True,False,None]},
             {'a':'x\\"\n\tπ🙂','b':{'c':[1,2,{'d':'e'}]},'c':[[],{},'a',None]},
             {'1':0,'a':-0.5,'b':1.2345678901234567,'c':0.0}]
    for _ in range(50):
        objects.append({f'key{i}':rng.choice([rng.randrange(-10**30,10**30), 'q"\\π'*rng.randrange(20),
                    [rng.randrange(100), {'x':'🙂','y':False}, None], {'nested':[True,0,[]]}]) for i in range(rng.randrange(8))})
    path=directory/'parser.json'
    for obj in objects:
        for ascii_mode in (False,True):
            path.write_text(json.dumps(obj,ensure_ascii=ascii_mode)+'\n')
            expected=expected_events(json.loads(path.read_text()))
            for chunk in (1,2,3,4,7,11,16,31,128):
                assert list(json_stream.object_events(path,chunk_size=chunk))==expected;valid+=1
    arrays=[[],[1,2,3],objects,[-0.123,1e100,True,None,'π']]
    for values in arrays:
        path.write_text(json.dumps(values,ensure_ascii=False))
        for chunk in (1,2,5,13):
            assert list(json_stream.array_items(path,chunk_size=chunk))==values;valid+=1
    malformed=['', ' ', '[]', '{', '{"x":1,}', '{"x":[1,]}', '{"x":01}', '{"x":1e}',
               '{"x":NaN}', '{"x":Infinity}', '{"x":-Infinity}', '{"x":1}x', '{"x":1,"x":2}',
               '{1:2}', '{"x":true false}', '{"x":[1 2]}', '{"x":"unterminated}']
    example=json.dumps({'x':[12.34e-20,'quote"',{'a':True}],'y':None})
    malformed.extend(example[:i] for i in range(len(example)))
    for value in malformed:
        path.write_text(value)
        for chunk in (1,3,11):
            try:list(json_stream.object_events(path,chunk_size=chunk))
            except (ValueError,json.JSONDecodeError):invalid+=1
            else:raise AssertionError(('Accepted invalid/truncated JSON',value,chunk))
    path.write_text(json.dumps({'x':'a'*129}))
    try:list(json_stream.object_events(path,chunk_size=7,maximum_value_chars=64))
    except ValueError:invalid+=1
    else:raise AssertionError('Value size limit not enforced')
    return dict(valid_chunked_parses=valid,rejected_invalid_cases=invalid)


def synthetic(directory):
    source=directory/'synthetic-source.json'
    checks=[dict(id='zero-first',n=4,r=2,check_rows=[3,12]),
            dict(id='unit',n=8,r=1,check_rows=[255]),
            dict(id='zero-middle',n=8,r=4,check_rows=[3,12,48,192]),
            dict(id='two-block',n=10,r=2,check_rows=[15,1008]),
            dict(id='zero-last',n=4,r=2,check_rows=[3,12])]
    source.write_text(json.dumps(dict(schema='d2-complete-check-domain-v1',minimum_length=4,maximum_length=10,check_spaces=checks)))
    index=directory/'synthetic-index';domain.create(source,index,4,10,2,export_legacy=True)
    expected=[]
    for check in checks:
        for k in range(1,check['n']//2-check['r']+1):
            expected.append(dict(index=len(expected),check_space_id=check['id'],n=check['n'],r=check['r'],k=k,
                                 check_rows=check['check_rows'],supported=k<=2))
    with domain.Domain(index) as actual:
        assert list(actual.tasks())==expected
        for i,value in enumerate(expected):assert actual.lookup(i)==value
        for start in range(len(expected)+1):
            for stop in range(start,len(expected)+1):assert list(actual.tasks(start,stop))==expected[start:stop]
        for bad in (-1,len(expected),len(expected)+1):
            try:actual.lookup(bad)
            except IndexError:pass
            else:raise AssertionError('Out of range task accepted')
    manifest=json.loads((index/'manifest.json').read_text())
    assert manifest['tasks']==expected and manifest['unsupported_tasks']==[i for i,t in enumerate(expected) if not t['supported']]
    return dict(checks=len(checks),zero_task_checks=3,tasks=len(expected),all_interval_boundaries_checked=True)


def legacy(index,manifest):
    authoritative=json.loads(manifest.read_text());expected=authoritative['tasks']
    with domain.Domain(index,sha(manifest)) as actual:
        count=0
        for value in actual.tasks():
            assert value==expected[count];assert actual.lookup(count)==value;count+=1
        assert count==len(expected)
        for ordinal,start,stop,check in actual.checks():
            assert check==authoritative['check_spaces'][ordinal]
            if start<stop:
                assert actual.lookup(start)==expected[start] and actual.lookup(stop-1)==expected[stop-1]
        for first in (0,len(expected)//3,len(expected)//2,len(expected)):
            stop=min(first+19,len(expected));assert list(actual.tasks(first,stop))==expected[first:stop]
    exported=index/'manifest.json'
    if exported.exists():assert sha(exported)==sha(manifest)
    return dict(index=str(index),manifest=str(manifest),manifest_sha256=sha(manifest),tasks_compared=count,
                lookup_checks=count,export_byte_identity_checked=exported.exists())


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--index',type=Path,action='append',default=[])
    parser.add_argument('--manifest',type=Path,action='append',default=[]);parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args();assert len(a.index)==len(a.manifest) and not a.output.exists();started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='fixtures-',dir=HERE) as temporary:
        path=Path(temporary);parsers=parser_cases(path);ranges=synthetic(path)
    comparisons=[legacy(i,m) for i,m in zip(a.index,a.manifest,strict=True)]
    result=dict(status='PASS',source_sha256=sha(Path(__file__)),implementation_hashes={name:sha(SOURCE/name) for name in ('domain.py','json_stream.py')},
                parser=parsers,synthetic_ranges=ranges,legacy_domains=comparisons,elapsed_seconds=time.monotonic()-started)
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))


if __name__=='__main__':main()
