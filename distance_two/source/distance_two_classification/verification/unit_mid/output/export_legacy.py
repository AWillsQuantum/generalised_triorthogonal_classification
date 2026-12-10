"""Read stable copies of live/aborted old canonical checkpoints without changing them."""
import pathlib,sqlite3,json,gzip,hashlib,shutil,sys
base=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);out.mkdir(exist_ok=False)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for k in (11,12):
 source=base/f'grouped-unit-q{k}';target=out/f'q{k}';target.mkdir()
 for name in ('inputs.json','groups.json'):shutil.copyfile(source/name,target/name)
 counts={};bindings={}
 with gzip.open(target/'anchors.jsonl.gz','wt') as stream:
  for f in sorted(source.glob('*.sqlite')):
   work=target/(f.stem+'-copy');work.mkdir()
   def current():return [p for p in (f,f.with_name(f.name+'-journal'),f.with_name(f.name+'-wal'),f.with_name(f.name+'-shm')) if p.exists()]
   for attempt in range(10):
    files=current();before={p.name:digest(p) for p in files}
    for p in files:shutil.copyfile(p,work/p.name)
    after={p.name:digest(p) for p in current()}
    if before==after and all(digest(work/p.name)==before[p.name] for p in files):break
    for p in work.iterdir():p.unlink()
   else:raise RuntimeError('No stable checkpoint snapshot '+str(f))
   c=sqlite3.connect(str(work/f.name));meta=dict(c.execute('select name,value from metadata'));count=0
   for phase,index,body,d in c.execute('select phase,idx,body,digest from records order by idx'):
    assert phase=='anchor' and hashlib.sha256(body.encode()).hexdigest()==d
    stream.write(json.dumps(dict(sqlite=f.name,metadata=meta,index=index,value=json.loads(body),value_sha256=d),separators=(',',':'))+'\n');count+=1
   counts[f.name]=count;bindings[f.name]=before;c.close()
 m=dict(source=str(source),counts=counts,stable_original_snapshots=bindings,files={f.name:digest(f) for f in target.iterdir() if f.is_file()},exporter_sha256=digest(pathlib.Path(__file__)))
 (target/'manifest.json').write_text(json.dumps(m,sort_keys=True)+'\n');print(k,sum(counts.values()),flush=True)
print(out)
