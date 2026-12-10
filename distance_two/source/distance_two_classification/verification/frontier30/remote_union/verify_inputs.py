"""Portable input verification only; the frozen union watcher performs publication."""
import argparse,hashlib,json,pathlib,shutil,sqlite3,sys

def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('manifest',type=pathlib.Path);p.add_argument('sha256');p.add_argument('--check-space',action='store_true');a=p.parse_args()
 assert digest(a.manifest)==a.sha256
 m=json.loads(a.manifest.read_bytes());assert m['schema']=='d2-portable-final-union-inputs-v1' and m['complete_sector_inputs'] is True
 root=a.root.resolve();assert root.name=='distance_two_classification'
 for name,v in m['files'].items():
  rel=pathlib.PurePosixPath(name);assert not rel.is_absolute() and '..' not in rel.parts
  file=root/name;assert file.resolve().is_relative_to(root) and file.is_file()
  assert file.stat().st_size==v['bytes'] and digest(file)==v['sha256'],name
 assert sum(v['bytes']for v in m['files'].values())==m['input_bytes']
 release=root/'verification/frontier30/final-union-watcher-source-manifest.json'
 assert digest(release)==m['frozen_watcher_release_sha256']=='5fe6701b5f2e65ac3a2220a357a448ef9b0a193d9865a0c9557a0e9d53a3b91f'
 for name,pin in json.loads(release.read_bytes())['sources'].items():assert digest(root/name)==pin
 assert digest(root/'verification/frontier30/final-union-run/plan.json')==m['plan_sha256']
 db=sqlite3.connect(':memory:');db.execute('create table t(x integer primary key)');db.execute('insert into t values(17)');assert db.execute('select x from t').fetchone()==(17,);db.close()
 free=shutil.disk_usage(root).free
 if a.check_space:assert free>=m['minimum_output_free_bytes'],'Insufficient verified filesystem free space'
 print(json.dumps(dict(status='PASS',scope='Transport/runtime verification; original frozen complete producer and independent audit remain mandatory',files=len(m['files']),bytes=m['input_bytes'],free_bytes=free,python=sys.version,sqlite=sqlite3.sqlite_version,manifest_sha256=a.sha256)),flush=True)
if __name__=='__main__':main()
