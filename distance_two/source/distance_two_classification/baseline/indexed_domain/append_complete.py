"""Append one independently audited complete H sweep without loading its H list."""
import argparse
import itertools
import json
from pathlib import Path
from domain import sha,array_json
from json_stream import object_events


def metadata(path):
    data={}
    for kind,key,value in object_events(path):
        if kind=='value':data[key]=value
        elif kind=='item' and key!='check_spaces':data.setdefault(key,[]).append(value)
        elif kind=='end':data.setdefault(key,[])
    return data


def checks(path):
    for kind,key,value in object_events(path):
        if kind=='item' and key=='check_spaces':yield value


def append(base,sweep,audit_path,output):
    if output.exists() or output.resolve()==base.resolve():raise ValueError('Use a fresh complete-domain output')
    before=sha(base);data=metadata(base);new=metadata(sweep);audit=json.loads(audit_path.read_text())
    assert data['schema']=='d2-complete-check-domain-v1'
    assert audit['schema']=='d2-check-sweep-audit-v1' and audit['passed'] is True
    assert audit['domain_sha256']==sha(sweep) and new['complete'] is True
    n=new['maximum_length'];assert n==new['minimum_length']==audit['length']==data['maximum_length']+1
    root=Path(__file__).resolve().parents[2]
    data['maximum_length']=n;data['native_sha256']=new['native_sha256']
    data['native_sha256_by_length'][str(n)]=new['native_sha256']
    data['base_domain']=dict(path=str(base.resolve().relative_to(root)),sha256=before)
    data['census'].append(dict(n=n,griesmer_rank_ceiling=new['rank_ceiling'],exhaustive_census=new['census'],
      excluded_distinct_syndrome_classes=audit['full_support_classes']-audit['eligible_classes'],retained_by_rank=audit['retained_by_rank'],
      receipt=str(sweep.resolve().relative_to(root)),receipt_sha256=sha(sweep),
      independent_audit=str(audit_path.resolve().relative_to(root)),independent_audit_sha256=sha(audit_path)))
    output.parent.mkdir(parents=True,exist_ok=True);temporary=output.with_suffix(output.suffix+'.building')
    with temporary.open('w') as stream:
        stream.write('{\n')
        for position,(key,value) in enumerate(data.items()):
            if position:stream.write(',\n')
            if key=='check_spaces':
                for piece in array_json(key,itertools.chain(checks(base),checks(sweep))):stream.write(piece)
            else:
                lines=json.dumps(value,indent=2).splitlines();stream.write('  '+json.dumps(key)+': '+lines[0])
                for line in lines[1:]:stream.write('\n  '+line)
        stream.write('\n}\n')
    assert sha(base)==before and sha(sweep)==audit['domain_sha256'];temporary.replace(output)
    return dict(output=str(output),sha256=sha(output),maximum_length=n)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('base','sweep','audit','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();print(json.dumps(append(a.base,a.sweep,a.audit,a.output)))


if __name__=='__main__':main()
