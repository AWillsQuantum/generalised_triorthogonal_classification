"""Small transport faults plus exact comparison of real local/Engaging part zero."""
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('transport',HERE/'fetch_partition_tar.py')
t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)

def archive(entries):
    out=io.BytesIO()
    with gzip.GzipFile(fileobj=out,mode='wb',mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode='w|',format=tarfile.USTAR_FORMAT) as tar:
            for name,data,kind in entries:
                info=tarfile.TarInfo(name);info.type=kind
                if kind==tarfile.REGTYPE:info.size=len(data)
                else:info.linkname='../../outside'
                tar.addfile(info,io.BytesIO(data) if info.size else None)
    return out.getvalue()

def main():
    out=HERE/'tar-fetch-controls';out.mkdir(exist_ok=True)
    source=out/'real-local-part0';remote=out/'real-engaging-part0'
    receipt=json.loads((source/'transport-receipt.json').read_bytes());auth=receipt['authority']
    expected=t.inspect(source,auth)
    need=t.need
    need(t.inspect(remote,auth)==expected,'Actual Engaging/local bytes differ')
    buf=io.BytesIO();t.emit(source,auth,buf);data=buf.getvalue()
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as f:
        entries=[(m.name,f.extractfile(m).read(),m.type) for m in f]
    rejected=[]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root=Path(tmp)
        def bad(name,blob,authority=auth):
            d=root/name;d.mkdir()
            try:t.receive(io.BytesIO(blob),d,authority)
            except (ValueError,EOFError,OSError,tarfile.TarError,KeyError):rejected.append(name)
            else:raise AssertionError('Accepted '+name)
        bad('truncated-gzip',data[:-8])
        bad('wrong-authority',data,dict(auth,plan_sha256='0'*64))
        bad('missing-file',archive(entries[:-1]))
        bad('repeated-file',archive(entries+[entries[-1]]))
        bad('unsafe-parent',archive(entries+[('../outside',b'x',tarfile.REGTYPE)]))
        bad('absolute-path',archive(entries+[('/outside',b'x',tarfile.REGTYPE)]))
        bad('symlink-member',archive(entries[:-1]+[(entries[-1][0],b'',tarfile.SYMTYPE)]))
        bad('hardlink-member',archive(entries[:-1]+[(entries[-1][0],b'',tarfile.LNKTYPE)]))
        broken=list(entries);name,body,kind=broken[-1];broken[-1]=(name,body+b'bad',kind)
        bad('changed-file',archive(broken))
        manifest=json.loads(entries[0][1]);manifest['files'][name]={'bytes':len(body)+3,'sha256':hashlib.sha256(body+b'bad').hexdigest()};broken[0]=(entries[0][0],t.packed(manifest),entries[0][2])
        bad('coherent-transport-rebind-bad-existing-seal',archive(broken))
        symlink=root/'source-link';shutil.copytree(source,symlink);p=symlink/'part-00000/scan/hits.txt';p.unlink();p.symlink_to(source.resolve()/'part-00000/scan/hits.txt')
        try:t.inspect(symlink,auth)
        except ValueError:rejected.append('source-symlink')
        else:raise AssertionError('Accepted source link')
        destination=root/'timed-out'
        try:t.transfer([sys.executable,'-c','import time;time.sleep(10)'],destination,auth,.1)
        except (ValueError,EOFError,OSError,tarfile.TarError):pass
        else:raise AssertionError('Timeout admitted')
        need(not destination.exists(),'Partial target published');rejected.append('deadline-no-publication')
        try:t.transfer([sys.executable,'-c','pass'],source,auth,1)
        except ValueError:rejected.append('existing-target')
        else:raise AssertionError('Existing target changed')
    report=dict(schema='d2-q10-partition-tar-controls-v1',status='PASS',real_remote_local_file_equality=len(expected['files']),payload_bytes=receipt['payload_bytes'],rejected=rejected,source_sha256=t.sha(HERE/'fetch_partition_tar.py'),test_sha256=t.sha(Path(__file__)),local_receipt_sha256=t.sha(source/'transport-receipt.json'),remote_receipt_sha256=t.sha(remote/'transport-receipt.json'))
    (out/'audit.json').write_bytes(t.packed(report));print(json.dumps(report))
if __name__=='__main__':main()
