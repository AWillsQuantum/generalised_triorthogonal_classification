"""Independently reconstruct every native shard input and source/build identity."""
import hashlib
import json
from pathlib import Path
import re
import tarfile

from audit_actual import D2,HERE,lines,rank,read,sha


def catalogue_logical(path,n):
    text=re.split(r'codes\s*:=',path.read_text())[-1]
    codes=re.findall(r'LinearCode\s*<\s*GF\(2\)\s*,\s*'+str(n)+r'\s*\|(.*?)>',text,re.S)
    result=[]
    for code in codes:
        rows=[]
        for bitstring in re.findall(r'\[\s*GF\(2\)\s*\|([^\]]+)\]',code):
            bits=[int(x) for x in bitstring.split(',')];assert len(bits)==n
            rows.append(sum(b<<j for j,b in enumerate(bits)))
        basis=[(1<<n)-1];logical=[]
        for row in rows:
            if rank(basis+[row])>len(basis):basis.append(row);logical.append(row)
        assert len(logical)==n//2-1;result.append(logical)
    return result


def main():
    program=D2/'baseline/selfdual_descent';build_path=program/'build/worker.build.json';build=read(build_path)
    assert build['binary_sha256']==sha(program/'build/worker')
    archived_sources={}
    for name,digest in build['inputs']['sources'].items():
        if sha(D2.parent/name)==digest:continue
        assert name=='distance_two_classification/baseline/selfdual_descent/build.py'
        archive=D2/'staging/descent-99869b7604138476.tar.gz'
        with tarfile.open(archive,'r:gz') as bundle:
            data=bundle.extractfile(name).read()
        assert hashlib.sha256(data).hexdigest()==digest
        preserved=HERE/'original-selfdual-build.py.txt'
        if preserved.exists():assert preserved.read_bytes()==data
        else:preserved.write_bytes(data)
        archived_sources[name]=dict(source_sha256=digest,archive_sha256=sha(archive),
                                  archive_path=str(archive.relative_to(D2)),preserved_copy=str(preserved.relative_to(D2)))
    for name,digest in build['inputs']['objects'].items():assert sha(Path(name))==digest,name
    reports=[]
    for n,k in ((26,12),(26,11),(28,13),(28,12),(30,14)):
        directory=D2/f'verification/selfdual-seeds/n{n}';proof=read(directory/f'q{k:02}-ledger.proof.json')
        assert proof['worker_sha256']==build['binary_sha256'] and proof['build_sha256']==sha(build_path)
        assert proof['driver_sha256']==sha(program/'unit_level.py')
        if proof['mode']=='seed':inputs=catalogue_logical(program/f'catalogues/{n}.magma',n)
        else:inputs=[v['logical_rows'] for v in lines(directory/f'q{k+1:02}-ledger.jsonl')]
        count=0
        for name,binding in proof['part_inventory'].items():
            path=directory/f'q{k:02}-parts'/name;receipt=read(path.with_suffix('.receipt.json'));metadata=receipt['inputs']
            assert all(metadata[key]==proof[key] for key in ('n','k','check_rows','mode','source','worker_sha256','build_sha256','driver_sha256'))
            start,size=metadata['start'],metadata['count'];payload=''.join(' '.join(map(str,row))+'\n' for row in inputs[start:start+size])
            assert len(inputs[start:start+size])==size and hashlib.sha256(payload.encode()).hexdigest()==metadata['input_sha256']
            data=lines(path);footer=data.pop();assert footer['kind']=='complete' and footer['inputs']==size and footer['distinct']==len(data)
            count+=size
        assert count==len(inputs)
        reports.append(dict(n=n,k=k,native_inputs_reconstructed=count,shards=len(proof['part_inventory'])))
    output=dict(status='PASS',source_sha256=sha(Path(__file__)),worker_build_sha256=sha(build_path),
                verified_build_sources=len(build['inputs']['sources']),verified_native_objects=len(build['inputs']['objects']),
                archived_sources=archived_sources,levels=reports)
    target=HERE/'provenance-audit.json';assert not target.exists();target.write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output))


if __name__=='__main__':main()
