"""Finite complete q0-to-q2 control against direct export and saved n28/r3 censuses."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import driver,indexed,import_level

HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path)
    parser.add_argument('--worker',type=Path,default=HERE.parent/'unit_distributed/build/worker')
    parser.add_argument('--build',type=Path,default=HERE.parent/'unit_distributed/build/worker.build.json')
    args=parser.parse_args();assert not args.output.exists();args.output.mkdir(parents=True)
    domain_path=D2/'baseline/tasks27-28.json';domain=json.loads(domain_path.read_text())
    name='n28-r3-c69d246942966745';h=next(h for h in domain['check_spaces'] if h['id']==name)
    driver.initialize_process_control();ledgers=[];indexes=[];summary=[]
    root=args.output/'q00.jsonl';driver.export(args.worker,28,0,h['check_rows'],root,seconds=60)
    ledgers.append(root)
    for q in (1,2):
        parent=ledgers[-1];directory=args.output/f'index{q-1:02}';index=indexed.make_index(parent,directory,32)
        indexes.append(directory/'index.json');paths=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[]
            for i in range(len(index['segments'])):
                path=args.output/f'q{q:02}-shards'/f'shard{i:04}.jsonl';paths.append(path)
                futures.append(pool.submit(indexed.shard,args.worker,directory/'index.json',i,path,'on',120))
            for future in futures:future.result()
        child=args.output/f'q{q:02}.jsonl';driver.merge(parent,paths,child);ledgers.append(child)
        direct=args.output/f'q{q:02}-direct.jsonl';driver.export(args.worker,28,q,h['check_rows'],direct,seconds=120,threads=2)
        expected=list(driver.ledger(direct));actual=list(driver.ledger(child));assert expected[0]==actual[0]
        assert [(x['key'],x['orbit_size'],x['automorphism_order']) for x in expected[1:]]==[(x['key'],x['orbit_size'],x['automorphism_order']) for x in actual[1:]]
        raw=args.output/f'q{q:02}-raw.jsonl';driver.materialize(args.worker,child,raw,seconds=120)
        task=next(t for t in domain['tasks'] if t['check_space_id']==name and t['k']==q)
        result=import_level.import_level(domain_path,args.output/'campaign',task['index'],child,raw,args.worker,args.build,ledgers[:-1],indexes)
        reference=D2/f'results/engaging/28-heavy-layers-3710647c1f344b6b/raw-cache/{name}/q{q:02}.receipt.json'
        saved=json.loads(reference.read_text());census=json.loads(raw.read_text().splitlines()[-1]);assert census==saved['census']
        summary.append(dict(q=q,passed=True,ledger_sha256=driver.digest(child),reference_sha256=driver.digest(reference),census=census,import_result=result))
    report=dict(status='PASS',scope='Actual n28/r3 H, complete q0-to-q2 controls; no missing outputs classified.',check=h,
        worker_sha256=driver.digest(args.worker),sources={str(p):driver.digest(p) for p in [Path(__file__),HERE/'driver.py',HERE/'indexed.py',HERE/'geometry.py',HERE/'import_level.py']},levels=summary)
    driver.atomic_json(args.output/'audit.json',report);print(json.dumps(report))

if __name__=='__main__':main()
