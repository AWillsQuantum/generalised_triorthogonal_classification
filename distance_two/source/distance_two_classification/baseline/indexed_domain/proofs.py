"""Bounded proof generation/import with exact global task indices and explicit exclusions."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import json
import os
from pathlib import Path
import sqlite3
import sys

from domain import Domain, sha, packed
from json_stream import array_items
ANALYSIS = Path(__file__).resolve().parents[2]/'analysis'
sys.path.insert(0, str(ANALYSIS))
from parallel_check_proofs import prepare
from propose_logical_pruning import reasons
from verify_logical_pruning import independently_applicable, verify_analysis


def generate(index, output, length, workers, chunk_size, first_chunk=0, stop_chunk=None):
    if min(workers, chunk_size) < 1:
        raise ValueError('Positive workers and chunk size required')
    output.mkdir(parents=True, exist_ok=True)
    with Domain(index) as domain:
        count = domain.metadata['check_space_counts_by_length'][str(length)]
        chunks = (count+chunk_size-1)//chunk_size
        stop_chunk = chunks if stop_chunk is None else stop_chunk
        if not 0 <= first_chunk <= stop_chunk <= chunks:
            raise ValueError('Chunk range outside complete index')
        common = dict(schema='d2-verified-check-proofs-v1', source_sha256=domain.manifest['source']['sha256'],
                      length=length, check_count=count, chunk_size=chunk_size,
                      generator_sha256=sha(ANALYSIS/'propose_logical_pruning.py'),
                      verifier_sha256=sha(ANALYSIS/'verify_logical_pruning.py'), driver_sha256=sha(Path(__file__)),
                      index_manifest_sha256=domain.index_sha256, scientific_domain_sha256=domain.domain_sha256)
        tasks = retained = completed = 0
        with ProcessPoolExecutor(max_workers=workers) as pool:
            pending = {}; next_chunk = first_chunk
            while pending or next_chunk < stop_chunk:
                while len(pending) < 2*workers and next_chunk < stop_chunk:
                    start = next_chunk*chunk_size
                    checks = [record[3] for record in domain.checks(length, start, min(count,start+chunk_size))]
                    identity = dict(common, first_check_index=start, group_size=len(checks))
                    pending[pool.submit(prepare, (output,identity,checks))] = next_chunk
                    next_chunk += 1
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    receipt = future.result(); del pending[future]
                    tasks += receipt['task_count']; retained += receipt['retained']; completed += 1
                if completed % 25 == 0:
                    print(json.dumps(dict(completed_chunks=completed,tasks=tasks,retained=retained)), flush=True)
        return dict(completed_chunks=completed,first_chunk=first_chunk,stop_chunk=stop_chunk,tasks=tasks,retained=retained)


def assemble(index, folders, output):
    if output.exists():
        raise ValueError('Use a fresh proof index output')
    temporary = output.with_name(output.name+f'.building-{os.getpid()}'); temporary.mkdir(parents=True)
    db = sqlite3.connect(temporary/'proofs.sqlite')
    db.executescript('''PRAGMA cache_size=-8192; PRAGMA temp_store=FILE;
      CREATE TABLE proofs (ordinal INTEGER PRIMARY KEY, check_id TEXT UNIQUE NOT NULL,
        task_start INTEGER NOT NULL, task_stop INTEGER NOT NULL, retained_mask INTEGER NOT NULL,
        quotient_dimension INTEGER NOT NULL, body TEXT NOT NULL);
      CREATE TABLE chunks (n INTEGER, first_check INTEGER, stop_check INTEGER, receipt_path TEXT,
        receipt_sha256 TEXT, records_sha256 TEXT, PRIMARY KEY(n,first_check));''')
    with Domain(index) as domain:
        expected_sources = {name:sha(ANALYSIS/name) for name in ('propose_logical_pruning.py','verify_logical_pruning.py','parallel_check_proofs.py')}
        allowed_drivers = {expected_sources['parallel_check_proofs.py'], sha(Path(__file__))}
        # This inventory is per chunk (typically 128 H), never per logical task.
        receipts = {}
        for folder in folders:
            for path in sorted(folder.glob('checks-*.receipt.json')):
                receipt=json.loads(path.read_text()); info=receipt['inputs']; key=(info['length'],info['first_check_index'])
                if key in receipts:
                    assert receipt == receipts[key][1], 'Conflicting duplicate proof chunk'
                else:
                    receipts[key]=(path,receipt)
        positions = Counter(); counts=Counter(); by_length={}; ordinal_expected=0
        for (length,start),(path,receipt) in sorted(receipts.items()):
            info=receipt['inputs']; artifact=path.with_name(path.name.replace('.receipt.json','.json'))
            assert info['schema']=='d2-verified-check-proofs-v1' and start==positions[length]
            assert info['source_sha256']==domain.manifest['source']['sha256']
            assert info['check_count']==domain.metadata['check_space_counts_by_length'][str(length)]
            assert info['generator_sha256']==expected_sources['propose_logical_pruning.py']
            assert info['verifier_sha256']==expected_sources['verify_logical_pruning.py']
            assert info['driver_sha256'] in allowed_drivers
            if 'index_manifest_sha256' in info:
                assert info['index_manifest_sha256']==domain.index_sha256 and info['scientific_domain_sha256']==domain.domain_sha256
            assert sha(artifact)==receipt['sha256']
            records=array_items(artifact); group=domain.checks(length,start,start+info['group_size'])
            tasks=retained=checks=0; local=by_length.setdefault(str(length),Counter())
            for (ordinal,first,stop,check),record in zip(group,records,strict=True):
                assert ordinal==ordinal_expected and record['check_space_id']==check['id']
                data=record['analysis']; verify_analysis(check,data)
                ks=[]
                for k in range(1,stop-first+1):
                    why=reasons({'k':k},data); assert why==independently_applicable({'k':k},data)
                    tasks+=1; local['tasks']+=1
                    if why:
                        local['excluded']+=1; local.update(why)
                    else:
                        ks.append(k); retained+=1; local['survivors']+=1
                assert ks==record['retained_k']
                mask=sum(1 << (k-1) for k in ks)
                db.execute('INSERT INTO proofs VALUES (?,?,?,?,?,?,?)',(ordinal,check['id'],first,stop,mask,data['quotient_dimension'],packed(data)))
                ordinal_expected+=1; checks+=1
            assert checks==info['group_size'] and (tasks,retained)==(receipt['task_count'],receipt['retained'])
            positions[length]+=checks; counts.update(tasks=tasks,retained=retained,checks=checks)
            db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?)',(length,start,start+checks,str(path),sha(path),sha(artifact)))
            db.commit()
        assert ordinal_expected==domain.metadata['check_count']
        assert counts['tasks']==domain.metadata['task_count']
        assert {str(n):positions[n] for n in range(domain.metadata['minimum_length'],domain.metadata['maximum_length']+1)}==domain.metadata['check_space_counts_by_length']
        db.close()
        manifest=dict(schema='d2-indexed-exclusion-certificates-v1',index_manifest_sha256=domain.index_sha256,
            scientific_domain_sha256=domain.domain_sha256,database_file='proofs.sqlite',database_sha256=sha(temporary/'proofs.sqlite'),
            task_count=counts['tasks'],check_count=counts['checks'],selected_count=counts['retained'],
            excluded_count=counts['tasks']-counts['retained'],counts_by_length=by_length,
            verifier_sources={str(ANALYSIS/name):value for name,value in expected_sources.items()},assembler_sha256=sha(Path(__file__)),
            census_semantics='Exclusion proves no projective nonzero-output protocol. It is not a zero raw isotropic census.')
        (temporary/'index.json').write_text(json.dumps(manifest,indent=2)+'\n'); temporary.replace(output)
        return manifest


class Proofs:
    def __init__(self,directory,domain,expected_manifest_sha256=None):
        directory=Path(directory); self.manifest_sha256=sha(directory/'index.json')
        if expected_manifest_sha256 is not None and expected_manifest_sha256!=self.manifest_sha256:
            raise ValueError('Proof manifest differs from pinned publication hash')
        self.manifest=json.loads((directory/'index.json').read_text())
        assert self.manifest['schema']=='d2-indexed-exclusion-certificates-v1'
        assert self.manifest['index_manifest_sha256']==domain.index_sha256
        assert self.manifest['scientific_domain_sha256']==domain.domain_sha256
        assert self.manifest['database_file']=='proofs.sqlite' and sha(directory/'proofs.sqlite')==self.manifest['database_sha256']
        self.connection=sqlite3.connect('file:'+str((directory/'proofs.sqlite').resolve())+'?mode=ro&immutable=1',uri=True)
        self.connection.execute('PRAGMA cache_size=-8192'); self.domain=domain
    def close(self): self.connection.close()
    def retained(self,first=0,stop=None):
        stop=self.domain.metadata['task_count'] if stop is None else stop
        if not 0<=first<=stop<=self.domain.metadata['task_count']: raise ValueError('Invalid global interval')
        for start,end,mask in self.connection.execute('SELECT task_start,task_stop,retained_mask FROM proofs WHERE task_stop>? AND task_start<? ORDER BY ordinal',(first,stop)):
            for index in range(max(first,start),min(stop,end)):
                if mask >> (index-start)&1: yield index
    def reason(self,index):
        task=self.domain.lookup(index)
        row=self.connection.execute('SELECT body FROM proofs WHERE check_id=?',(task['check_space_id'],)).fetchone()
        if row is None: raise ValueError('Missing proof for required check space')
        return reasons(task,json.loads(row[0]))


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='mode',required=True)
    g=sub.add_parser('generate');g.add_argument('index',type=Path);g.add_argument('output',type=Path)
    g.add_argument('--length',type=int,required=True);g.add_argument('--workers',type=int,required=True)
    g.add_argument('--chunk-size',type=int,default=128);g.add_argument('--first-chunk',type=int,default=0);g.add_argument('--stop-chunk',type=int)
    a=sub.add_parser('assemble');a.add_argument('index',type=Path);a.add_argument('output',type=Path);a.add_argument('folders',type=Path,nargs='+')
    args=p.parse_args()
    if not __debug__: raise RuntimeError('Verification assertions must be enabled')
    if args.mode=='generate': result=generate(args.index,args.output,args.length,args.workers,args.chunk_size,args.first_chunk,args.stop_chunk)
    else: result=assemble(args.index,args.folders,args.output)
    print(json.dumps(result))


if __name__=='__main__': main()
