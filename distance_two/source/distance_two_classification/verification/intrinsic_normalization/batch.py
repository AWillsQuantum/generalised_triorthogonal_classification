"""Normalize finite slices of physical tensor inputs and replay each basis against its matrix."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def packed(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'))


def xor_rows(rows, selection):
    w=0
    while selection:
        b=selection&-selection
        w^=rows[b.bit_length()-1];selection^=b
    return w


def physical_words(rows):
    bits=[]
    for j,row in enumerate(rows):
        bits.append(row.bit_count()&1)
        bits.extend((v&row).bit_count()&1 for v in rows[:j])
        bits.extend((rows[a]&rows[b]&row).bit_count()&1 for a in range(j) for b in range(a+1,j))
    return [sum(x<<j for j,x in enumerate(bits[i:i+64])) for i in range(0,len(bits),64)]


def verify(row,value):
    rows=row['intrinsic_physical_rows'];q=len(rows)
    if value['q']!=q or physical_words(rows)!=row['words']:raise ValueError('Intrinsic input mismatch')
    if not value['bounded']:
        if 'basis' in value or 'words' in value:raise ValueError('Unresolved key published')
        return
    basis=value['basis'];pivots={}
    if len(basis)!=q or any(x<=0 or x>=1<<q for x in basis):raise ValueError('Invalid basis dimensions')
    for x in basis:
        while x and x.bit_length() in pivots:x^=pivots[x.bit_length()]
        if not x:raise ValueError('Dependent basis vectors')
        pivots[x.bit_length()]=x
    if value['words']!=physical_words([xor_rows(rows,v) for v in basis]):raise ValueError('Physical basis replay failed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('corpus',type=Path);p.add_argument('output',type=Path);p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--part',type=int,required=True);p.add_argument('--parts',type=int,required=True)
    p.add_argument('--threads',type=int,required=True);p.add_argument('--seconds',type=int,default=1200)
    a=p.parse_args()
    assert __debug__ and a.threads>0 and 0<=a.part<a.parts
    corpus=json.loads((a.corpus/'corpus.json').read_bytes())
    file=a.corpus/'inputs.jsonl';assert sha(file)==corpus['inputs_sha256']
    binary=a.worker.resolve();build=json.loads(binary.with_suffix('.build.json').read_bytes());assert sha(binary)==build['binary_sha256']
    identity=dict(corpus_sha256=sha(a.corpus/'corpus.json'),input_sha256=sha(file),worker_sha256=sha(binary),
                  build_sha256=sha(binary.with_suffix('.build.json')),driver_sha256=sha(Path(__file__)),parts=a.parts,part=a.part)
    a.output.mkdir(parents=True,exist_ok=True)
    state=a.output/f'part-{a.part:03}.sqlite'
    db=sqlite3.connect(state,timeout=2)
    db.executescript('CREATE TABLE IF NOT EXISTS metadata(id INTEGER PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS answers(idx INTEGER PRIMARY KEY,data TEXT NOT NULL);')
    previous=db.execute('select value from metadata where id=1').fetchone()
    if previous and previous[0]!=packed(identity):raise ValueError('Checkpoint inputs differ')
    if not previous:db.execute('insert into metadata values(1,?)',(packed(identity),));db.commit()
    expected={}
    for i,line in enumerate(file.open()):
        if i%a.parts==a.part:expected[i]=json.loads(line)
    assert i+1==corpus['inputs']
    completed={}
    for idx,data in db.execute('select idx,data from answers'):
        value=json.loads(data);verify(expected[idx],value);completed[idx]=value
    def solve(idx):
        row=expected[idx];q=len(row['intrinsic_physical_rows']);words=row['words']
        proc=subprocess.run([str(binary)],input=' '.join(map(str,[q,*words]))+'\n',text=True,capture_output=True,check=True,timeout=a.seconds)
        value=json.loads(proc.stdout);verify(row,value);return idx,value
    with ThreadPoolExecutor(max_workers=a.threads) as pool:
        futures=[pool.submit(solve,i) for i in expected if i not in completed]
        for f in as_completed(futures):
            idx,value=f.result();db.execute('insert into answers values(?,?)',(idx,packed(value)));db.commit();completed[idx]=value
    assert completed.keys()==expected.keys()
    dest=a.output/f'part-{a.part:03}.jsonl'
    temp=dest.with_suffix('.writing')
    with temp.open('w') as f:
        for i in sorted(completed):f.write(packed([i,completed[i]])+'\n')
    temp.replace(dest)
    summary=dict(identity=identity,complete=True,rows=len(completed),bounded=sum(x['bounded'] for x in completed.values()),data_sha256=sha(dest))
    (a.output/f'part-{a.part:03}.receipt.json').write_text(packed(summary)+'\n')
    print(summary,flush=True)


if __name__=='__main__':main()
