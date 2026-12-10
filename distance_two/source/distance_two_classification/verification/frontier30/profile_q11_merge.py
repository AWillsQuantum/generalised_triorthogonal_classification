"""Measure the final table writer and replay on a finite cohort sample."""
import collections
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import union_contract as contract
import union_audit_v2 as audit

D=contract.D
H=Path(__file__).resolve().parent
LENGTH=1_000_000


def main():
    cohort=D/'results/unit30-q11-cohort-a985d61b18e4e02b/positive'
    receipt=contract.read(cohort/'independent-stream-audit.json')
    source=cohort/'frontier.jsonl.gz'
    assert receipt['status']=='PASS' and not receipt['complete_physical_domain']
    assert contract.sha(source)==receipt['inputs']['frontier']['sha256']
    with tempfile.TemporaryDirectory(dir=H) as tmp:
        temp=Path(tmp)
        db=sqlite3.connect(temp/'example-index.sqlite')
        db.execute('PRAGMA cache_size=-65536')
        db.execute('PRAGMA temp_store=FILE')
        db.executescript('CREATE TABLE identities(oid TEXT PRIMARY KEY,sector TEXT,q INTEGER); '
                         'CREATE TABLE costs(oid TEXT,input_n INTEGER,space_N INTEGER,w INTEGER,ordinal INTEGER,PRIMARY KEY(oid,input_n,space_N,w));')
        raw=temp/'example-jsonl.gz'
        tab=temp/'example.csv'
        fingerprint=hashlib.sha256()
        costs=collections.Counter()
        with gzip.open(source,'rt') as f,raw.open('wb') as sink,gzip.GzipFile(filename='',fileobj=sink,mode='wb',compresslevel=1,mtime=0) as gz,tab.open('w',newline='') as t:
            for _ in range(receipt['prior_classes_retained']):next(f)
            start=time.monotonic()
            wr=csv.writer(t)
            wr.writerow(contract.FIELDS)
            for ordinal,line in enumerate(itertools.islice(f,LENGTH)):
                row=json.loads(line)
                assert contract.role_for(row)=='alternating11' and row['d_Z']==2 and row['N']==row['k']+row['r']
                assert row['n']==30 and row['intrinsic_k']==11 and row['w']==row['N']==12
                key=(row['output_id'],row['n'],row['N'],row['w'])
                assert db.execute('INSERT OR IGNORE INTO identities VALUES(?,?,?)',(key[0],'alternating11',11)).rowcount==1
                db.execute('INSERT INTO costs VALUES(?,?,?,?,?)',(*key,ordinal))
                packed=(contract.pack(row)+'\n').encode()
                gz.write(packed);fingerprint.update(packed)
                wr.writerow([row[k] for k in contract.FIELDS])
                costs[key[1:]]+=1
                if (ordinal+1)%100_000==0:db.commit()
        db.commit()
        assert sum(costs.values())==db.execute('SELECT count(*) FROM costs').fetchone()[0]==LENGTH
        with tab.open('rb') as source_csv,(temp/'example-csv.gz').open('wb') as out,gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0,compresslevel=1) as compressed:
            while block:=source_csv.read(1<<20):compressed.write(block)
        build=time.monotonic()-start
        start=time.monotonic()
        with gzip.open(raw,'rb') as retained,gzip.open(source,'rb') as original,tab.open(newline='') as csv_stream:
            for _ in range(receipt['prior_classes_retained']):next(original)
            digest=hashlib.sha256()
            csv_rows=csv.reader(csv_stream)
            assert next(csv_rows)==list(audit.FIELDS)
            index=db.execute('SELECT c.oid,c.input_n,c.space_N,c.w,c.ordinal,i.sector,i.q FROM costs c JOIN identities i USING(oid) ORDER BY c.ordinal')
            dimensions=collections.Counter()
            distribution=collections.Counter()
            for ordinal,(line,stored,key,fields) in enumerate(zip(itertools.islice(original,LENGTH),retained,index,csv_rows,strict=True)):
                now=json.loads(stored)
                assert json.loads(line)==now and audit.classify(now)=='alternating11'
                assert now['n']<=30 and now['d_Z']==2 and now['N']==now['k']+now['r']
                assert now['intrinsic_k']<=now['k'] and now['intrinsic_k']+1<=now['w']<=now['N']
                assert key==(now['output_id'],now['n'],now['N'],now['w'],ordinal,'alternating11',11)
                assert fields==[str(now[k]) for k in audit.FIELDS]
                dimensions[now['intrinsic_k']]+=1
                distribution[now['n'],now['N'],now['w']]+=1
                digest.update((audit.pack(now)+'\n').encode())
        assert digest.digest()==fingerprint.digest() and ordinal+1==LENGTH
        assert dimensions=={11:LENGTH} and distribution==costs
        assert list(db.execute('SELECT sector,count(*) FROM identities GROUP BY sector'))==[('alternating11',LENGTH)]
        assert not db.execute('SELECT 1 FROM identities i WHERE NOT EXISTS(SELECT 1 FROM costs c WHERE c.oid=i.oid)LIMIT 1').fetchone()
        with gzip.open(temp/'example-csv.gz','rb') as f,tab.open('rb') as uncompressed:
            while block:=f.read(1048576):assert block==uncompressed.read(len(block))
            assert not uncompressed.read(1)
        elapsed=time.monotonic()-start
        db.close()
        report=dict(status='PASS',schema='d2-q11-measured-final-writer-sample-v1',source_sha256=receipt['inputs']['frontier']['sha256'],
                    rows=LENGTH,producer_seconds=build,sampled_row_replay_seconds=elapsed,sqlite_bytes=(temp/'example-index.sqlite').stat().st_size,
                    compressed_json_bytes=raw.stat().st_size,source_programs={p.name:contract.sha(p) for p in [Path(__file__),H/'union_contract.py',H/'union.py',H/'union_audit_v2.py']},
                    scope='Finite performance estimate using actual new cohort rows. Fresh one-million-row SQLite index. The full independent sector and union audits have additional checks. This is no certificate of any new output.')
        (H/'q11-merge-throughput.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report),flush=True)


if __name__=='__main__':
    main()
