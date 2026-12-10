"""Disk-backed receipt merge and exact missing-task report for indexed domains."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from domain import Domain, sha, packed
from json_stream import object_events
from proofs import Proofs


def add_frontier(db,row,priority):
    assert row['d_Z']==2 and row['N']==row['k']+row['r']
    key=row['output_id']; costs=(row['n'],row['N'],row['w'])
    old=db.execute('SELECT n,full_space,w,priority FROM frontier WHERE output_id=? AND n<=? AND full_space<=? AND w<=?',(key,*costs)).fetchall()
    if old:
        if len(old)!=1 or tuple(old[0][:3])!=costs or old[0][3]<=priority: return
    db.execute('DELETE FROM frontier WHERE output_id=? AND n>=? AND full_space>=? AND w>=?',(key,*costs))
    db.execute('INSERT INTO frontier VALUES (?,?,?,?,?,?,?)',(key,*costs,row['intrinsic_k'],priority,packed(row)))


def receipt_science(path,domain,proofs,db):
    metadata={}; count=weight=0; digest=hashlib.sha256()
    task=None; index=None; candidate_index=0
    for kind,key,value in object_events(path):
        if kind=='value':
            metadata[key]=value
            if key=='inputs':
                task=value['task'];index=task['index']
                assert value['domain_sha256']==domain.domain_sha256 and task==domain.lookup(index)
        elif kind=='item' and key=='candidates':
            if task is None: raise ValueError('Receipt inputs must precede candidate stream')
            assert (value['n'],value['r'],value['k'])==(task['n'],task['r'],task['k'])
            assert value['kind']=='candidate' and value['d_Z']==2 and value['orbit_size']>0
            count+=1;weight+=value['orbit_size'];digest.update(json.dumps(value,sort_keys=True,separators=(',',':')).encode());digest.update(b'\n')
            row=dict(value,source_task=index)
            # Fixed-width priority reproduces original global-task, then native-candidate order.
            add_frontier(db,row,f'1:{index:020d}:{candidate_index:020d}');candidate_index+=1
    assert metadata['schema']=='d2-logical-task-result-v1' and task is not None
    census=metadata['census'];assert census['kind']=='census' and census['mode']=='orbits'
    assert all(census[k]==task[k] for k in ('n','r','k'))
    assert (count,weight)==(census['nonzero_representatives'],census['weighted_nonzero'])
    why=proofs.reason(index)
    if why:
        assert count==weight==0,'Excluded task produced a nonzero output'
        if 'alternating_rank' in why: assert census['weighted_subspaces']==0
        elif {'unavoidable_collision','fibre_capacity'}.intersection(why): assert census['weighted_projective']==0
    digest.update(json.dumps(census,sort_keys=True,separators=(',',':')).encode());semantic_hash=digest.hexdigest()
    previous=db.execute('SELECT science_sha256 FROM completed WHERE task_index=?',(index,)).fetchone()
    if previous:
        assert previous[0]==semantic_hash,'Scientific mismatch between task replicas'
    else:
        db.execute('INSERT INTO completed VALUES (?,?,?,?,?)',(index,task['n'],semantic_hash,count,weight.__str__()))
    db.execute('INSERT INTO receipts VALUES (?,?,?,?)',(index,str(path),sha(path),metadata['inputs']['worker_sha256']))
    return count


def merge(index,proof_directory,folders,output,baseline=None,baseline_certification=None,expected_index_manifest_sha256=None,expected_proof_manifest_sha256=None):
    if not expected_index_manifest_sha256 or not expected_proof_manifest_sha256:
        raise ValueError('Merge requires trusted published index and proof manifest SHA256 pins')
    if output.exists(): raise ValueError('Use a fresh merge directory')
    temporary=output.with_name(output.name+f'.building-{os.getpid()}');temporary.mkdir(parents=True)
    db=sqlite3.connect(temporary/'merge.sqlite')
    # SQLite identifiers are case-insensitive: full_space is uncompressed N.
    db.executescript('''PRAGMA cache_size=-8192; PRAGMA temp_store=FILE;
      CREATE TABLE completed(task_index INTEGER PRIMARY KEY,n INTEGER,science_sha256 TEXT,candidates INTEGER,weighted_nonzero TEXT);
      CREATE TABLE receipts(task_index INTEGER,path TEXT PRIMARY KEY,sha256 TEXT,worker_sha256 TEXT);
      CREATE TABLE frontier(output_id TEXT,n INTEGER,full_space INTEGER,w INTEGER,intrinsic_k INTEGER,priority TEXT,body TEXT,
        PRIMARY KEY(output_id,n,full_space,w));''')
    with Domain(index,expected_index_manifest_sha256=expected_index_manifest_sha256) as domain:
        domain.verify()
        proofs=Proofs(proof_directory,domain,expected_manifest_sha256=expected_proof_manifest_sha256);baseline_record=None
        if baseline:
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from merge import validate_baseline
            data,baseline_record=validate_baseline(baseline,baseline_certification)
            assert baseline_record['maximum_length']+1==domain.metadata['minimum_length']
            for i,row in enumerate(data['protocols']):add_frontier(db,row,f'0:{i:020d}')
        for folder in folders:
            # Campaign task receipts are immediate children; no traversal into raw/cache archives.
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.name.startswith('task-') and entry.name.endswith('-orbits.json') and entry.is_file():
                        receipt_science(Path(entry.path),domain,proofs,db);db.commit()
        completed=iter(db.execute('SELECT task_index FROM completed ORDER BY task_index'));actual=next(completed,None)
        counts={str(n):Counter() for n in range(domain.metadata['minimum_length'],domain.metadata['maximum_length']+1)}
        with (temporary/'missing-task-indices.jsonl').open('w') as missing:
            for ordinal,start,stop,check in domain.checks():
                row=proofs.connection.execute('SELECT task_start,task_stop,retained_mask FROM proofs WHERE ordinal=?',(ordinal,)).fetchone()
                assert row is not None and tuple(row[:2])==(start,stop)
                mask=row[2];counter=counts[str(check['n'])]
                for task_index in range(start,stop):
                    counted=actual is not None and actual[0]==task_index;excluded=not(mask>>(task_index-start)&1)
                    counter['expected_tasks']+=1;counter['counted_tasks']+=int(counted)
                    counter['proved_excluded_tasks']+=int(excluded);counter['counted_and_excluded_tasks']+=int(counted and excluded)
                    counter['complete_tasks']+=int(counted or excluded)
                    if counted:actual=next(completed,None)
                    if not(counted or excluded):counter['missing_tasks']+=1;missing.write(str(task_index)+'\n')
            assert actual is None
        for counter in counts.values():counter['complete']=counter['expected_tasks']==counter['complete_tasks']
        # Check every surviving physical matrix; optimum-width proof remains the independent certification step.
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]));from run import check_matrix,exact_distance_and_coefficient
        for (body,) in db.execute('SELECT body FROM frontier'):
            row=json.loads(body);_,columns=check_matrix(row['generator_matrix_rows'],row['k'])
            assert exact_distance_and_coefficient(columns,row['k'])==(2,row['error_coefficient'])
        db.commit()
        cutoff=baseline_record['maximum_length'] if baseline_record else None
        if cutoff is not None:
            for n,counter in counts.items():
                if not counter['complete']:break
                cutoff=int(n)
        result=dict(schema='d2-indexed-task-frontier-v1',domain_sha256=domain.domain_sha256,index_manifest_sha256=domain.index_sha256,
            proof_manifest_sha256=proofs.manifest_sha256,baseline=baseline_record,continuous_maximum_length=cutoff,
            complete=all(c['complete'] for c in counts.values()),coverage=counts,
            missing_task_indices=dict(path='missing-task-indices.jsonl',sha256=sha(temporary/'missing-task-indices.jsonl')),
            protocols_count=db.execute('SELECT COUNT(*) FROM frontier').fetchone()[0],
            output_classes=db.execute('SELECT COUNT(DISTINCT output_id) FROM frontier').fetchone()[0],
            enumerated_tasks=db.execute('SELECT COUNT(*) FROM completed').fetchone()[0],
            raw_candidates=db.execute('SELECT COALESCE(SUM(candidates),0) FROM completed').fetchone()[0],
            census_semantics='Actual censuses and proved exclusions remain distinct; no weighted counts are synthesized.',
            merger_sha256=sha(Path(__file__)))
        with (temporary/'protocols.jsonl').open('w') as stream:
            for (body,) in db.execute('SELECT body FROM frontier ORDER BY intrinsic_k,output_id,n,full_space,w'):stream.write(body+'\n')
        db.close();proofs.close()
        result.update(database_sha256=sha(temporary/'merge.sqlite'),protocols_sha256=sha(temporary/'protocols.jsonl'))
        (temporary/'coverage.json').write_text(json.dumps(result,indent=2)+'\n');temporary.replace(output)
        return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('index',type=Path);p.add_argument('proofs',type=Path)
    p.add_argument('output',type=Path);p.add_argument('folders',type=Path,nargs='+');p.add_argument('--baseline',type=Path);p.add_argument('--baseline-certification',type=Path)
    p.add_argument('--expected-index-manifest-sha256',required=True);p.add_argument('--expected-proof-manifest-sha256',required=True)
    a=p.parse_args();print(json.dumps(merge(a.index,a.proofs,a.folders,a.output,a.baseline,a.baseline_certification,a.expected_index_manifest_sha256,a.expected_proof_manifest_sha256)))


if __name__=='__main__':main()
