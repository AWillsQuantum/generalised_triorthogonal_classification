"""Compact grouped-level state and immutable evidence helpers."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import zipfile


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()


def packed(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def value_hash(value):return hashlib.sha256(packed(value)).hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp-'+str(os.getpid()))
    temporary.write_bytes(packed(value)+b'\n');temporary.replace(path)


def helpers(root):
    root=Path(root).resolve();sys.path.insert(0,str(root))
    result={name:importlib.import_module(name) for name in ['prove_groups','resolve_level']}
    for name,module in result.items():
        if Path(module.__file__).resolve()!=root/(name+'.py'):raise ValueError('Incorrect grouping helper module')
    result['process_control']=importlib.import_module('process_control')
    result['schedule']=importlib.import_module('width').schedule
    return result


def source_hashes(root):
    root=Path(root).resolve();repo=root.parents[2];baseline=root.parents[1]/'baseline'
    paths=[root/'prove_groups.py',root/'resolve_level.py',baseline/'run.py',baseline/'staged_production/pipeline.py',baseline/'staged_production/candidate.py',baseline/'staged_production/raw_stage.py',baseline/'staged_production/process_control.py',repo/'research/verification/width.py',repo/'code/code/protocol_checks.py',repo/'code/code/space_codec.py']
    return {str(p):sha(p) for p in paths}


class Ledger:
    def __init__(self,path,identity):
        self.db=sqlite3.connect(path)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA journal_mode=DELETE')
        self.db.execute('CREATE TABLE IF NOT EXISTS metadata (name TEXT PRIMARY KEY,value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS records (phase TEXT,idx INTEGER,body TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(phase,idx))')
        encoded=packed(identity).decode();old=self.db.execute('SELECT value FROM metadata WHERE name=?',('identity',)).fetchone()
        if old and old[0]!=encoded:raise ValueError('Checkpoint belongs to different immutable inputs')
        if not old:self.db.execute('INSERT INTO metadata VALUES (?,?)',('identity',encoded));self.db.commit()
    def read(self,phase):
        out={}
        for index,body,digest in self.db.execute('SELECT idx,body,digest FROM records WHERE phase=? ORDER BY idx',(phase,)):
            value=json.loads(body)
            if value_hash(value)!=digest:raise ValueError('Checkpoint record hash mismatch')
            out[index]=value
        return out
    def put_many(self,phase,items):
        with self.db:
            for index,value in items:
                body=packed(value).decode();digest=value_hash(value)
                old=self.db.execute('SELECT body,digest FROM records WHERE phase=? AND idx=?',(phase,index)).fetchone()
                if old:
                    if old!=(body,digest):raise ValueError('Checkpoint result changed')
                else:self.db.execute('INSERT INTO records VALUES (?,?,?,?)',(phase,index,body,digest))
    def close(self):self.db.close()


def archive(path,members):
    """Write a deterministic single-file archive; never replace unequal evidence."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+'.tmp-'+str(os.getpid()))
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
            z.writestr(info,data)
    if path.exists():
        if sha(path)!=sha(temporary):temporary.unlink();raise ValueError('Existing immutable archive differs')
        temporary.unlink()
    else:temporary.replace(path)
    return sha(path)
