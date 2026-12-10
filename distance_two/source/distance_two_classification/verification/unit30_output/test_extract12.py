"""Real sealed-stream extraction controls across prior, bounded-new and finite-new classes."""
import pathlib,sqlite3,json
import extract12
H=pathlib.Path(__file__).resolve().parent;D=H.parents[1];directory=D/'results/unit30-q12-v1';expected='30e73d6123923f6b8fb45b81407c3932de5efb6f18b3b13f7166d44a745e64bc';out=H/'extraction12-controls';assert not out.exists();out.mkdir()
with sqlite3.connect('file:'+str((directory/'index.sqlite').resolve())+'?mode=ro',uri=True)as db:
 queries=[('prior',"SELECT output_id FROM classes WHERE dominated=1 LIMIT1"),('bounded_new',"SELECT output_id FROM classes WHERE output_id LIKE'NQ12_%'AND dominated=0 LIMIT1"),('finite_new',"SELECT output_id FROM classes WHERE output_id LIKE'FQ12L31-%'LIMIT1")]
 ids=[(tag,db.execute(sql.replace('LIMIT1','LIMIT 1')).fetchone()[0])for tag,sql in queries]
records=[]
for tag,oid in ids:
 value=extract12.extract(directory,oid,expected);p=out/(tag+'.json');p.write_bytes(extract12.encode(value));records.append(dict(kind=tag,output_id=oid,path=str(p.relative_to(D)),sha256=extract12.sha(p)));print(tag,oid,flush=True)
try:extract12.extract(directory,ids[0][1],'0'*64)
except AssertionError:pass
else:raise AssertionError('Wrong external identity pin accepted')
p=out/'audit.json';p.write_bytes(extract12.encode(dict(schema='d2-unit30-q12-real-extraction-controls-v1',status='PASS',identity_sha256=expected,witnesses=records,rejected_wrong_external_identity=True,extractor_sha256=extract12.sha(H/'extract12.py'),test_sha256=extract12.sha(pathlib.Path(__file__)))));print(extract12.sha(p))
