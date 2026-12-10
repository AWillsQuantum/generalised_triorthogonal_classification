"""Lossless bounded-memory storage for the unchanged projective native stream."""
import hashlib
import json
from math import factorial
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import zstandard
from common import sha


def check_footer(footer, entry, n, lines):
    required=dict(kind='projective_complete',input_orbits=entry['count'],input_projective_orbits=entry['count'],
                  input_projective_mass=entry['mass'],support_order=factorial(n),distinct_projective_orbits=lines-1,
                  admissible_functionals=entry['admissible_functionals'],weighted_incidence=entry['weighted_incidence'])
    if any(footer.get(key)!=value for key,value in required.items()):
        raise ValueError('Native footer differs from independently indexed incidence')


def replay(path, receipt, inputs, entry, n):
    if (receipt['schema']!='d2-projective-native-zstd-v1' or receipt['native']['inputs']!=inputs
            or receipt['storage_source_sha256']!=sha(Path(__file__).resolve())
            or receipt['storage']['codec']!='zstandard' or receipt['storage']['level']!=3
            or receipt['storage']['compressed_sha256']!=sha(path)):
        raise ValueError('Changed compressed native checkpoint')
    digest=hashlib.sha256();count=size=0;last=None;buffer=b''
    with path.open('rb')as source,zstandard.ZstdDecompressor().stream_reader(source)as decoded:
        while block:=decoded.read(1<<20):
            digest.update(block);size+=len(block);buffer+=block
            if size>receipt['storage']['raw_bytes']:raise ValueError('Decoded checkpoint exceeds its bound')
            lines=buffer.split(b'\n');buffer=lines.pop()
            count+=len(lines)
            if lines:last=lines[-1]
            if len(buffer)>1<<20:raise ValueError('Overlong native line')
    if buffer or last is None:raise ValueError('Truncated native stream')
    footer=json.loads(last)
    check_footer(footer,entry,n,count)
    if (digest.hexdigest()!=receipt['native']['output_sha256'] or size!=receipt['storage']['raw_bytes']
            or count!=receipt['storage']['lines'] or footer!=receipt['footer']):
        raise ValueError('Compressed native payload no longer matches its original byte digest')
    return footer


def produce(old, worker, payload, inputs, entry, n, k, target, deadline):
    """Keep the exact stdout bytes; publish compressed file then receipt last."""
    receipt_path=target.with_suffix('.receipt.json')
    if time.monotonic()>=deadline:raise TimeoutError('Finite native range deadline exhausted')
    if receipt_path.exists():
        receipt=json.loads(receipt_path.read_bytes());replay(target,receipt,inputs,entry,n)
        if time.monotonic()>=deadline:raise TimeoutError('Checkpoint replay exhausted shared deadline')
        return receipt,True
    # The caller owns the immutable campaign lane lock. Only uncommitted,
    # range-specific scratch files can be removed on restart.
    for stale in target.parent.glob('.'+target.name+'.*'):
        if stale.is_file():stale.unlink()
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Finite native range deadline exhausted')
    started=time.monotonic();temporary=None;error_path=None;process=None;timer=None
    timeout=threading.Event()
    try:
        with tempfile.NamedTemporaryFile(prefix='.'+target.name+'.',dir=target.parent,delete=False)as output, \
             tempfile.NamedTemporaryFile(prefix='.'+target.name+'.stderr.',dir=target.parent,delete=False)as error:
            temporary=Path(output.name);error_path=Path(error.name)
            process=old.process_control.start([str(worker.resolve()),'down',str(n),str(k+1),str((1<<n)-1)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=error,separate_group=True)
            def expire():
                timeout.set();old.stop(process)
            timer=threading.Timer(remaining,expire);timer.daemon=True;timer.start()
            process.stdin.write(payload);process.stdin.close()
            digest=hashlib.sha256();size=lines=0;last=None
            maximum_lines=entry['count']*((1<<(k+1))-1)+1
            with zstandard.ZstdCompressor(level=3).stream_writer(output,closefd=False)as compressed:
                while line:=process.stdout.readline(1<<20):
                    if not line.endswith(b'\n'):raise ValueError('Overlong or truncated native line')
                    compressed.write(line);digest.update(line);size+=len(line);lines+=1;last=line
                    if lines>maximum_lines or size>maximum_lines*1024:raise ValueError('Native output exceeds exact functional bound')
            process.wait();timer.cancel();timer.join()
            if timeout.is_set():raise TimeoutError('Native range deadline exhausted')
            if process.returncode:raise RuntimeError('Native worker failed: '+error_path.read_text(errors='replace')[-4096:])
            if last is None:raise ValueError('Empty native range output')
            footer=json.loads(last);check_footer(footer,entry,n,lines)
            output.flush()
        record=dict(schema='d2-projective-native-zstd-v1',native=dict(inputs=inputs,output_sha256=digest.hexdigest()),
                    storage=dict(codec='zstandard',level=3,python_zstandard_version=zstandard.__version__,
                                 compressed_sha256=sha(temporary),compressed_bytes=temporary.stat().st_size,raw_bytes=size,lines=lines),
                    footer=footer,storage_source_sha256=sha(Path(__file__).resolve()),wall_seconds=time.monotonic()-started)
        if target.exists():
            if sha(target)!=record['storage']['compressed_sha256']:raise ValueError('Uncommitted target differs from reproduced stream')
            temporary.unlink();temporary=None
        else:temporary.replace(target);temporary=None
        old.publish(receipt_path,old.packed(record));return record,False
    finally:
        if timer is not None:timer.cancel();timer.join()
        if process is not None:
            old.stop(process);old.process_control.finished(process)
        if temporary is not None:temporary.unlink(missing_ok=True)
        if error_path is not None:error_path.unlink(missing_ok=True)
