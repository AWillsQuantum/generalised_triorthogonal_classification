"""Resolve a complete unit-check level using explicit tensor bases and distributed anchors."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from math import comb
import json
from pathlib import Path
import subprocess
import sys

from unit_level import full_mass, materialize, packed, publish, sha
from unit_tensor import replay as replay_canonical


def load_level(directory, spec):
    task = spec['task']
    n, k = task['n'], task['k']
    assert task['r'] == 1 and task['check_rows'] == [(1 << n) - 1]
    prefix = directory / f'q{k:02}-ledger.jsonl'
    proof_file = prefix.with_suffix('.proof.json')
    proof = json.loads(proof_file.read_bytes())
    raw_file = directory / f'q{k:02}-raw.jsonl'
    assert proof['schema'] == 'd2-unit-descent-complete-v1'
    assert (proof['n'],proof['k'],proof['mass']) == (n,k,full_mass(n,k))
    assert proof['raw_sha256'] == sha(raw_file) and proof['ledger_sha256'] == sha(prefix)
    raw = [json.loads(line) for line in raw_file.open()]
    census = raw.pop()
    assert census == proof['census'] and census['weighted_subspaces'] == proof['mass']
    assert len(raw) == census['nonzero_representatives']
    assert sum(row['orbit_size'] for row in raw) == census['weighted_nonzero']
    return raw, census, proof, sha(proof_file)


def group_records(a, records, directory, grouping):
    def run(start):
        chunk = records[start:start+64]
        payload = ''.join(' '.join(map(str,row['logical_rows']))+'\n' for row in chunk)
        run = subprocess.run([str(a.group.resolve()),'256'],input=payload,text=True,capture_output=True,
                             timeout=a.seconds,check=True)
        outputs = [json.loads(line) for line in run.stdout.splitlines()]
        return [(grouping.replay(row,out),out['grouped']) for row,out in zip(chunk,outputs,strict=True)]

    keys, members, bounded = {}, [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for chunk in pool.map(run,range(0,len(records),64)):
            for (dimension,words,basis),small in chunk:
                anchor = keys.setdefault((dimension,words),len(members))
                members.append([anchor,basis])
                bounded += small
    anchors = {str(i):dict(dimension=d,key=words) for (d,words),i in keys.items()}
    publish(directory/'groups.json',packed(dict(anchors=anchors,members=members,bounded=bounded)))
    print(len(records),'candidates grouped into',len(keys),'anchors',flush=True)


def check_groups(records, path, grouping):
    doc = json.loads(path.read_bytes())
    members = doc['members']
    anchors = {int(i):v for i,v in doc['anchors'].items()}
    assert set(anchors) == {anchor for anchor,_ in members}
    for i,(row,(anchor,basis)) in enumerate(zip(records,members,strict=True)):
        assert 0 <= anchor <= i and members[anchor][0] == anchor
        key = anchors[anchor]
        grouping.replay(row,dict(grouped=True,q=key['dimension'],key=key['key'],basis_in_logical_rows=basis))
    return members,anchors


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('group','solve','assemble'))
    p.add_argument('raw',type=Path); p.add_argument('spec',type=Path); p.add_argument('campaign',type=Path)
    p.add_argument('--helpers',type=Path,required=True); p.add_argument('--group',type=Path,required=True)
    p.add_argument('--tensor',type=Path,required=True); p.add_argument('--workers',type=int,default=1)
    p.add_argument('--shards',type=int,default=1); p.add_argument('--shard',type=int,default=0)
    p.add_argument('--seconds',type=int,default=3600)
    a=p.parse_args()
    assert __debug__ and 0<=a.shard<a.shards and a.workers>0
    sys.path.insert(0,str(a.helpers))
    import prove_groups as grouping
    sys.path.insert(0,str(a.helpers.parents[1]/'baseline/grouped_levels'))
    from common import Ledger
    from width import schedule
    spec=json.loads(a.spec.read_bytes())
    task=spec['task']; n,k=task['n'],task['k']
    assert k<=13
    records,census,proof,proof_hash=load_level(a.raw,spec)
    directory=a.campaign/f'grouped-unit-q{k:02}'
    directory.mkdir(parents=True,exist_ok=True)
    builds={}
    for name,binary in [('group',a.group),('tensor',a.tensor)]:
        receipt=binary.with_suffix('.build.json'); digest=sha(binary)
        assert json.loads(receipt.read_bytes())['binary_sha256']==digest
        builds[name]=dict(binary_sha256=digest,build_sha256=sha(receipt))
    inputs=dict(spec=spec,ledger_proof_sha256=proof_hash,raw_sha256=proof['raw_sha256'],builds=builds,
              shards=a.shards,driver_sha256=sha(Path(__file__)),group_replay_sha256=sha(Path(grouping.__file__)),
              tensor_replay_sha256=sha(Path(__file__).with_name('unit_tensor.py')),
              ledger_reader_sha256=sha(Path(__file__).with_name('unit_level.py')),
              width_sha256=sha(Path(sys.modules['width'].__file__)))
    publish(directory/'inputs.json',packed(inputs))
    if a.phase=='group':
        group_records(a,records,directory,grouping)
        return
    group_file=directory/'groups.json'
    members,anchors=check_groups(records,group_file,grouping)
    identity=dict(inputs_sha256=sha(directory/'inputs.json'),groups_sha256=sha(group_file))
    def check(index, output):
        return replay_canonical(records[index],output)
    if a.phase=='solve':
        database=Ledger(directory/f'shard-{a.shard:03}.sqlite',dict(identity,shard=a.shard))
        existing=database.read('anchor')
        indices=sorted(i for i in anchors if i%a.shards==a.shard)
        assert set(existing).issubset(indices)
        for i,v in existing.items():check(i,v)
        def run(i):
            cmd=[str(a.tensor.resolve()),'--witness',str(k),*map(str,records[i]['logical_rows'])]
            value=json.loads(subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=a.seconds).stdout)
            check(i,value)
            return i,value
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            pending=[pool.submit(run,i) for i in indices if i not in existing]
            for future in as_completed(pending):
                i,value=future.result()
                database.put_many('anchor',[(i,value)])
                existing[i]=value
        assert set(existing)==set(indices)
        publish(directory/f'anchors-{a.shard:03}.jsonl',b''.join(packed([i,existing[i]]) for i in indices))
        print(len(indices),'verified canonical anchor witnesses',flush=True)
        return
    canonical={};parts={}
    for shard in range(a.shards):
        file=directory/f'anchors-{shard:03}.jsonl'
        parts[file.name]=sha(file)
        for line in file.open():
            i,out=json.loads(line)
            assert i in anchors and i%a.shards==shard and i not in canonical
            canonical[i]=check(i,out)
    assert set(canonical)==set(anchors)
    candidates=[]
    for raw,(anchor,_) in zip(records,members,strict=True):
        assert all(raw[key]==task[key] for key in ('n','k','r','check_rows'))
        assert materialize(raw['logical_rows'],n)==(True,raw['intrinsic_k'])
        assert raw['d_Z']==2 and raw['error_coefficient']==comb(n,2)
        name=canonical[anchor]; d=name['intrinsic_k']
        assert d==raw['intrinsic_k']
        key=('Q' if name['canonicalization']=='lexicographic' else 'GQ')+str(d)+'_'+''.join(f'{w:016x}' for w in name['output_words'])
        rows=[format(w,f'0{n}b')[::-1] for w in [*raw['logical_rows'],*raw['check_rows']]]
        width=schedule(rows,k,list(range(1,n+1)))
        assert width['width']==k+1
        candidates.append(dict(raw,kind='candidate',output_id=key,**{key:name[key] for key in ('output_words','canonicalization')},
                               generator_matrix_rows=rows,N=k+1,w=k+1,schedule=width))
    source=dict(task=task,domain_sha256=spec['domain_sha256'],mode='orbits',worker_sha256=proof['worker_sha256'],
                execution=dict(kind='selfdual-descent-grouped-unit-v1',tensor_worker_sha256=builds['tensor']['binary_sha256']))
    dest=a.campaign/f'task-{task["index"]:06d}-orbits.json'
    publish(dest,packed(dict(schema='d2-logical-task-result-v1',inputs=source,census=census,candidates=candidates,
                worker_stdout_sha256=proof['raw_sha256'],descent_evidence=dict(identity,parts=parts,anchors=len(anchors),
                width_proof='The full-rank last prefix and nonzero final check column give k+1; the literal order attains it.'))))
    print(len(candidates),'resolved physical candidates',flush=True)


if __name__=='__main__':main()
