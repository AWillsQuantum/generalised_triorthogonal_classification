"""Bounded parallel replay of unchanged independent H proofs, then atomic SQLite publication."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,wait,FIRST_COMPLETED
import json,os,sqlite3
from pathlib import Path
from domain import Domain,sha,packed
from proofs import ANALYSIS,reasons,independently_applicable,verify_analysis


def verify_chunk(payload):
    artifact,receipt,checks=payload
    assert sha(artifact)==receipt['sha256'];records=json.loads(artifact.read_text())
    assert len(records)==receipt['inputs']['group_size']==len(checks)
    rows=[];counts=Counter()
    for (ordinal,first,stop,check),record in zip(checks,records,strict=True):
        assert record['check_space_id']==check['id'];data=record['analysis'];verify_analysis(check,data);ks=[]
        for k in range(1,stop-first+1):
            why=reasons({'k':k},data);assert why==independently_applicable({'k':k},data);counts['tasks']+=1
            if why:counts['excluded']+=1;counts.update(why)
            else:ks.append(k);counts['survivors']+=1
        assert ks==record['retained_k']
        rows.append((ordinal,check['id'],first,stop,sum(1<<(k-1) for k in ks),data['quotient_dimension'],packed(data)))
    assert (counts['tasks'],counts['survivors'])==(receipt['task_count'],receipt['retained'])
    return rows,dict(counts)


def assemble(index,folders,output,index_pin,workers):
    if output.exists() or workers<1:raise ValueError('Fresh output and positive workers required')
    temporary=output.with_name(output.name+f'.building-{os.getpid()}');temporary.mkdir(parents=True)
    db=sqlite3.connect(temporary/'proofs.sqlite')
    db.executescript('''PRAGMA cache_size=-8192;PRAGMA temp_store=FILE;
      CREATE TABLE proofs(ordinal INTEGER PRIMARY KEY,check_id TEXT UNIQUE NOT NULL,task_start INTEGER NOT NULL,
        task_stop INTEGER NOT NULL,retained_mask INTEGER NOT NULL,quotient_dimension INTEGER NOT NULL,body TEXT NOT NULL);
      CREATE TABLE chunks(n INTEGER,first_check INTEGER,stop_check INTEGER,receipt_path TEXT,receipt_sha256 TEXT,
        records_sha256 TEXT,PRIMARY KEY(n,first_check));''')
    with Domain(index,expected_index_manifest_sha256=index_pin) as domain:
        sources={name:sha(ANALYSIS/name) for name in ('propose_logical_pruning.py','verify_logical_pruning.py','parallel_check_proofs.py')}
        drivers={sources['parallel_check_proofs.py'],sha(Path(__file__).with_name('proofs.py'))};receipts={}
        for folder in folders:
            for path in folder.glob('checks-*.receipt.json'):
                receipt=json.loads(path.read_text());info=receipt['inputs'];key=(info['length'],info['first_check_index'])
                if key in receipts:assert receipts[key][1]==receipt,'Conflicting duplicate proof chunks'
                else:receipts[key]=(path,receipt)
        positions=Counter();ordinal_expected=0
        def payloads():
            nonlocal ordinal_expected
            for (length,start),(path,receipt) in sorted(receipts.items()):
                info=receipt['inputs'];artifact=path.with_name(path.name.replace('.receipt.json','.json'))
                assert info['schema']=='d2-verified-check-proofs-v1' and start==positions[length]
                assert info['source_sha256']==domain.manifest['source']['sha256']
                assert info['check_count']==domain.metadata['check_space_counts_by_length'][str(length)]
                assert info['generator_sha256']==sources['propose_logical_pruning.py']
                assert info['verifier_sha256']==sources['verify_logical_pruning.py'] and info['driver_sha256'] in drivers
                if 'index_manifest_sha256' in info:
                    assert info['index_manifest_sha256']==domain.index_sha256 and info['scientific_domain_sha256']==domain.domain_sha256
                checks=list(domain.checks(length,start,start+info['group_size']))
                assert len(checks)==info['group_size']>0
                for ordinal,first,stop,check in checks:assert ordinal==ordinal_expected;ordinal_expected+=1
                positions[length]+=len(checks)
                yield (artifact,receipt,checks),(length,start,path,sha(path),receipt['sha256'])
        iterator=iter(payloads());finished=False;counts=Counter();by_length={};completed=0
        with ProcessPoolExecutor(max_workers=workers) as pool:
            pending={}
            while pending or not finished:
                while not finished and len(pending)<2*workers:
                    item=next(iterator,None)
                    if item is None:finished=True
                    else:
                        payload,binding=item;pending[pool.submit(verify_chunk,payload)]=binding
                if not pending:continue
                done,_=wait(pending,return_when=FIRST_COMPLETED)
                for future in done:
                    length,start,path,receipt_hash,records_hash=pending.pop(future);rows,local=future.result()
                    db.executemany('INSERT INTO proofs VALUES (?,?,?,?,?,?,?)',rows)
                    db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?)',(length,start,start+len(rows),str(path),receipt_hash,records_hash))
                    by_length.setdefault(str(length),Counter()).update(local)
                    counts.update(tasks=local['tasks'],retained=local.get('survivors',0),checks=len(rows));db.commit();completed+=1
                if completed%250==0:print(json.dumps(dict(verified_chunks=completed,verified_checks=counts['checks'])),flush=True)
        assert ordinal_expected==counts['checks']==domain.metadata['check_count']
        assert counts['tasks']==domain.metadata['task_count']
        assert {str(n):positions[n] for n in range(domain.metadata['minimum_length'],domain.metadata['maximum_length']+1)}==domain.metadata['check_space_counts_by_length']
        db.close()
        manifest=dict(schema='d2-indexed-exclusion-certificates-v1',index_manifest_sha256=domain.index_sha256,
            scientific_domain_sha256=domain.domain_sha256,database_file='proofs.sqlite',database_sha256=sha(temporary/'proofs.sqlite'),
            task_count=counts['tasks'],check_count=counts['checks'],selected_count=counts['retained'],excluded_count=counts['tasks']-counts['retained'],
            counts_by_length=by_length,verifier_sources={str(ANALYSIS/name):digest for name,digest in sources.items()},
            assembler_sha256=sha(Path(__file__)),validation_workers=workers,maximum_pending_chunks=2*workers,
            producer_dependencies={str(Path(__file__).with_name(name)):sha(Path(__file__).with_name(name)) for name in ('domain.py','proofs.py','json_stream.py')},
            census_semantics='Exclusion proves no projective nonzero-output protocol. It is not a zero raw isotropic census.')
        (temporary/'index.json').write_text(json.dumps(manifest,indent=2)+'\n');temporary.replace(output);return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('index',type=Path);p.add_argument('output',type=Path);p.add_argument('folders',type=Path,nargs='+')
    p.add_argument('--index-manifest-sha256',required=True);p.add_argument('--workers',type=int,default=4);a=p.parse_args()
    if not __debug__:raise RuntimeError('Verification requires assertions')
    print(json.dumps(assemble(a.index,a.folders,a.output,a.index_manifest_sha256,a.workers)))


if __name__=='__main__':main()
